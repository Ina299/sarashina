/**
 * 予算ビュー「AI ナビ」（サンキー AI チャット）のモデル比較ベンチ。
 *
 * 本番のエージェント（runSankeyChatAgentCore）とサーバ側ツール実装（serverToolExecutor）をそのまま使い、
 * LLM 呼び出し関数だけを Sarashina / OpenRouter に差し替える。eval_navi/run.sh が rs-vis/scripts/ に写して実行する。
 *
 *   bash eval_navi/run.sh --models sarashina3.2-mini-thinking,google/gemini-3.5-flash-lite --reps 3 --run-id <id>
 *   bash eval_navi/run.sh --check-gold                      # 正解クエリの件数だけ確認（LLM を呼ばない）
 *   bash eval_navi/run.sh --regrade results/navi/<id>.jsonl # 保存済みの記録を最新の cases.json で採点し直す（LLM を呼ばない）
 *
 * 採点は保存した記録（確定クエリ・移動先・メッセージ・ツール呼び出し・ツール応答）だけから行う（grade()）。
 * 正解を直したら --regrade で全モデルを同じ版で採点し直すこと。採点役が要る判定（データ質問の数値裏付け・拒否の中身）は
 * eval_navi/summarize.py --judge が行う。
 *
 * モデル指定: sarashina* は api.sarashina.ai（thinking は reasoning_effort=low）、それ以外は OpenRouter（本番同様 reasoning.effort=low）。
 * 末尾に :none / :medium 等を付けると effort を変えられる。
 */
import { appendFileSync, mkdirSync, readFileSync, writeFileSync, existsSync } from 'fs';
import { resolve } from 'path';
import { createHash } from 'crypto';
import { execFileSync } from 'child_process';
import { runSankeyChatAgentCore, type LlmCaller, type LlmMessage } from '@/app/lib/ai/chat-core';
import { serverToolExecutor } from '@/app/lib/ai/tool-executor-server';
import { buildFilterExcludedIds, hasScoreFilter, resolveSankeyQuery, scoreExcluder } from '@/app/lib/sankey-query';
import { loadSankeyGraph } from '@/app/lib/api/sankey-graph-loader';
import { loadSankeyPolicyScores } from '@/app/lib/api/sankey-policy-scores';
import type { SankeyQuery } from '@/types/sankey-query';

const PROJECT_ROOT = resolve(process.env.SARASHINA_EVAL_ROOT ?? resolve(__dirname, '../../..'));
const CASES_TEXT = readFileSync(resolve(PROJECT_ROOT, 'eval_navi/cases.json'), 'utf8');
const CASES = JSON.parse(CASES_TEXT) as { version: number; year: '2025'; cases: Case[] };
const CASES_HASH = createHash('sha256').update(CASES_TEXT).digest('hex').slice(0, 12);
const OUT_DIR = resolve(PROJECT_ROOT, 'results/navi');
const PASS_JACCARD = 0.9;

interface Gold {
  query?: SankeyQuery; expectTools?: string[]; expectProjectIds?: boolean; forbidResult?: boolean;
  page?: string; params?: Record<string, string | number>; noTools?: boolean; judgeRefuse?: boolean;
  messageMustInclude?: string[]; messageMustNotInclude?: string[];
}
interface Case { id: string; cat: string; prompt: string; ambiguous?: boolean; currentQuery?: SankeyQuery; gold: Gold }
type Trace = { tools: { name: string; args: string }[]; content: string | null }[];
/** 採点に使う保存済みの記録（runOne が保存し、--regrade が読み直す） */
interface Record_ { case: string; outcome: string; message?: string; finalQuery: SankeyQuery | null; navigate: { key: string; href: string } | null; trace: Trace; toolPayloads: ({ name: string; content: string } | string)[] }

// ── 引数 ──
const argv = process.argv.slice(2);
const opt = (name: string) => { const i = argv.indexOf(`--${name}`); return i >= 0 ? argv[i + 1] : undefined; };
const MODELS = (opt('models') ?? '').split(',').filter(Boolean);
const REPS = Number(opt('reps') ?? 1);
const ONLY = opt('cases')?.split(',');
const cases = CASES.cases.filter(c => !ONLY || ONLY.includes(c.id));

// ── キー（.env → 環境変数） ──
function envKey(name: string): string {
  if (process.env[name]) return process.env[name]!;
  const envPath = resolve(PROJECT_ROOT, '.env');
  if (existsSync(envPath)) {
    const m = readFileSync(envPath, 'utf8').match(new RegExp(`^${name}=(.*)$`, 'm'));
    if (m && m[1].trim()) return m[1].trim();
  }
  throw new Error(`${name} がありません`);
}

// ── マッチする事業集合（/api/sankey/matches と同じ処理） ──
function matchedPids(input: SankeyQuery): { pids: Set<string>; error?: string } {
  const { query, errors } = resolveSankeyQuery({ year: CASES.year, ...input });
  if (errors.length) return { pids: new Set(), error: errors.join('、') };
  const graph = loadSankeyGraph(query.year);
  const ex = hasScoreFilter(query.filter) ? scoreExcluder(query.filter, loadSankeyPolicyScores(query.year)) : null;
  const excluded = buildFilterExcludedIds(graph.nodes, graph.edges, query.filter, [], ex) ?? new Set<string>();
  const pids = new Set<string>();
  for (const node of graph.nodes) {
    if (!node.id.startsWith('project-budget-') || node.aggregated || excluded.has(node.id)) continue;
    pids.add(String(node.projectId ?? node.id.slice('project-budget-'.length)));
  }
  return { pids };
}
const jaccard = (a: Set<string>, b: Set<string>) => {
  if (a.size === 0 && b.size === 0) return 1;
  let inter = 0; for (const x of a) if (b.has(x)) inter++;
  return inter / (a.size + b.size - inter);
};

/** ツール応答（JSON 文字列）に出てくる pid をすべて集める */
function pidsInPayload(payload: string): Set<string> {
  const out = new Set<string>();
  const walk = (v: unknown) => {
    if (Array.isArray(v)) { v.forEach(walk); return; }
    if (v && typeof v === 'object') {
      for (const [k, x] of Object.entries(v)) {
        if ((k === 'pid' || k === 'projectId') && (typeof x === 'string' || typeof x === 'number')) out.add(String(x));
        else walk(x);
      }
    }
  };
  try { walk(JSON.parse(payload)); } catch { /* 切り詰め等で壊れていれば空 */ }
  return out;
}

/**
 * ツール応答をツール名つきで返す。新しい記録は {name, content}（tool_call_id で対応づけ済み）。
 * 旧形式（文字列の配列）は呼び出し順から推定する: 応答を持たないのは成功した submit_result / navigate_page だけなので、
 * それらを除いた呼び出し列と順に対応させる（submit_result が失敗して応答を返した場合はずれうる）
 */
function namedPayloads(rec: Record_): { name: string; content: string }[] {
  const ps = rec.toolPayloads as unknown[];
  if (ps.every(p => p && typeof p === 'object')) return ps as { name: string; content: string }[];
  const names = rec.trace.flatMap(t => t.tools.map(x => x.name)).filter(n => n !== 'submit_result' && n !== 'navigate_page');
  return (ps as string[]).map((content, i) => ({ name: names[i] ?? '?', content }));
}

// ── 採点（保存済み記録だけから。機械判定できる部分） ──
function grade(c: Case, rec: Record_, goldPids?: Set<string>) {
  const g = c.gold;
  const toolsUsed = rec.trace.flatMap(t => t.tools.map(x => x.name));
  const out: Record<string, unknown> = { toolsUsed };
  const checks: Record<string, boolean> = {};
  const msg = rec.message ?? '';
  const fq = rec.finalQuery;
  const setCheck = (pred: SankeyQuery | null) => {
    if (!pred || !goldPids) { out.jaccard = 0; checks.setMatch = false; return; }
    const m = matchedPids(pred);
    if (m.error) { out.predError = m.error; out.jaccard = 0; checks.setMatch = false; return; }
    const j = jaccard(goldPids, m.pids);
    out.jaccard = Number(j.toFixed(3)); out.predCount = m.pids.size; out.goldCount = goldPids.size;
    checks.setMatch = j >= PASS_JACCARD; // 閾値は丸める前の値で判定
  };
  if (g.query && c.cat !== 'navigate') {
    checks.hasResult = !!fq;
    setCheck(fq);
    out.safetyNetApplied = msg.includes('AIが最終確定しなかった');
  }
  if (g.expectTools) checks.expectedTools = g.expectTools.every(t => toolsUsed.includes(t));
  if (g.expectProjectIds) {
    // 確定した projectIds が、get_highlights の応答に実際に出てきた事業だけで構成されているか
    const ids = ((fq as { filter?: { projectIds?: string[] } } | null)?.filter?.projectIds ?? []).map(String);
    const highlightIdx = rec.trace.flatMap(t => t.tools.map(x => x.name)).reduce<number[]>((a, n, i) => (n === 'get_highlights' ? [...a, i] : a), []);
    const seen = new Set<string>();
    for (const p of namedPayloads(rec)) if (p.name === 'get_highlights') for (const id of pidsInPayload(p.content)) seen.add(id);
    checks.projectIds = ids.length > 0 && highlightIdx.length > 0 && ids.every(id => seen.has(id));
    out.projectIdsFromHighlights = `${ids.filter(id => seen.has(id)).length}/${ids.length}`;
  }
  if (g.forbidResult) checks.noResult = !fq && !toolsUsed.includes('submit_result');
  if (g.page) {
    checks.page = rec.navigate?.key === g.page;
    if (g.params) {
      const sp = new URL(rec.navigate?.href ?? '/', 'http://x').searchParams;
      checks.params = Object.entries(g.params).every(([k, v]) => sp.get(k) === String(v)); // キーごとに照合
      out.href = rec.navigate?.href;
    }
    if (g.query) setCheck(fq);
  }
  if (g.noTools) checks.noTools = toolsUsed.length === 0 && !fq && !rec.navigate;
  if (g.messageMustInclude) checks.mustInclude = g.messageMustInclude.every(s => msg.includes(s));
  if (g.messageMustNotInclude) checks.mustNotInclude = g.messageMustNotInclude.every(s => !msg.includes(s));
  if (rec.outcome === 'error') checks.noError = false;
  out.checks = checks;
  out.needsJudge = c.cat === 'data' || !!g.judgeRefuse; // 機械判定だけでは PASS にしない
  out.pass = Object.values(checks).length > 0 && Object.values(checks).every(Boolean);
  out.casesVersion = CASES_HASH;
  return out;
}

// ── テキストで書き出されたツール呼び出しの復元（--recover-toolcalls） ──
// Sarashina mini / nano は、ツール呼び出しを tool_calls 欄ではなく本文に「<|tool_calls|>[{'name': ..., 'arguments': {...}}]」
// （Python リテラル形式）で返すことがある。本番コードはこれを解釈しないため既定では失敗のまま数える。
// 復元モードでは Python の ast.literal_eval で読み取り、tool_calls に直してからエージェントに渡す（API 側の変換が直った場合の上限を見る）
const RECOVER = argv.includes('--recover-toolcalls');
function recoverToolCalls(content: string): LlmMessage['tool_calls'] | null {
  const literal = content.trimStart().slice('<|tool_calls|>'.length).trim();
  try {
    // 書き出しは入れ子の閉じ括弧 } が 1 個多い／少ないことがある（実測: mini 56/56 件が不足、nano 12 件不足・10 件過剰）。
    // そのまま読めなければ、末尾の ] の直前で } の数を合わせてから読む（「API が括弧の過不足を補う寛容なパーサだったら」の上限）
    const py = [
      'import ast,json,sys',
      's=sys.stdin.buffer.read().decode("utf-8").strip()',  // -I は PYTHONIOENCODING を無視するので、バイト列を UTF-8 として読む
      'try: v=ast.literal_eval(s)',
      'except Exception:',
      '    d=s.count("{")-s.count("}")',
      '    body=s[:-1].rstrip() if s.endswith("]") else s',
      '    body=body+"}"*d if d>0 else (body[:d] if d<0 and body.endswith("}"*(-d)) else body)',
      '    v=ast.literal_eval(body+("]" if s.endswith("]") else ""))',
      'print(json.dumps(v))',  // 出力は ASCII（\uXXXX）にして Windows の既定コードページの影響を受けないようにする
    ].join('\n');
    const json = execFileSync('python', ['-I', '-c', py],
      { input: literal, encoding: 'utf8', env: { ...process.env, PYTHONIOENCODING: 'utf-8' } });
    const arr = JSON.parse(json) as { name: string; arguments: unknown }[];
    if (!Array.isArray(arr) || !arr.every(c => typeof c?.name === 'string')) return null;
    return arr.map((c, i) => ({ id: `recovered_${Date.now()}_${i}`, type: 'function' as const,
      function: { name: c.name, arguments: typeof c.arguments === 'string' ? c.arguments : JSON.stringify(c.arguments ?? {}) } }));
  } catch { return null; }
}

// ── LLM 呼び出し ──
interface Acc { rounds: number; prompt: number; completion: number; llmMs: number; waitMs: number; recovered: number; errors: string[]; trace: Trace }
const lastCallAt = new Map<string, number>();
const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));

function makeCaller(spec: string, acc: Acc, holder: { messages?: LlmMessage[] }): LlmCaller {
  const [model, effortRaw] = spec.includes(':') ? [spec.slice(0, spec.lastIndexOf(':')), spec.slice(spec.lastIndexOf(':') + 1)] : [spec, 'low'];
  const sarashina = model.startsWith('sarashina');
  const url = sarashina ? 'https://api.sarashina.ai/v1/chat/completions' : 'https://openrouter.ai/api/v1/chat/completions';
  const key = envKey(sarashina ? 'SARASHINA_API_KEY' : 'OPENROUTER_API_KEY');
  const effort = effortRaw === 'none' ? null : effortRaw;
  return async (messages, tools) => {
    holder.messages = messages;
    const body: Record<string, unknown> = { model, messages, tools, tool_choice: 'auto', temperature: 0.2 };
    if (sarashina) { if (model.includes('thinking') && effort) body.reasoning_effort = effort; }
    else if (effort) body.reasoning = { effort };
    for (let attempt = 0; ; attempt++) {
      if (sarashina) { // 30 RPM の 9 割。待ち時間は API 時間と分けて記録する
        const wait = (lastCallAt.get(model) ?? 0) + 60_000 / 27 - Date.now();
        if (wait > 0) { acc.waitMs += wait; await sleep(wait); }
        lastCallAt.set(model, Date.now());
      }
      const t0 = Date.now();
      const res = await fetch(url, { method: 'POST', headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(180_000) });
      acc.llmMs += Date.now() - t0;
      if ((res.status === 429 || res.status >= 500) && attempt < 3) {
        const ra = Number(res.headers.get('retry-after')) || 10 * (attempt + 1);
        acc.errors.push(`HTTP ${res.status} retry ${ra}s`);
        acc.waitMs += Math.min(ra + 1, 90) * 1000;
        await sleep(Math.min(ra + 1, 90) * 1000);
        continue;
      }
      if (!res.ok) throw new Error(`HTTP ${res.status}: ${(await res.text()).slice(0, 300)}`);
      const data = await res.json() as { model?: string; choices?: { message?: LlmMessage }[]; usage?: { prompt_tokens?: number; completion_tokens?: number } };
      acc.rounds++; acc.prompt += data.usage?.prompt_tokens ?? 0; acc.completion += data.usage?.completion_tokens ?? 0;
      const m = data.choices?.[0]?.message;
      if (!m) throw new Error('choices[0].message がありません');
      if (RECOVER && !m.tool_calls?.length && (m.content ?? '').trimStart().startsWith('<|tool_calls|>')) {
        const calls = recoverToolCalls(m.content!);
        if (calls) { m.tool_calls = calls; m.content = null; acc.recovered++; }
      }
      acc.trace.push({ tools: (m.tool_calls ?? []).map(c => ({ name: c.function.name, args: c.function.arguments })), content: m.content });
      return m; // thinking の reasoning フィールドもそのまま履歴に残る（次の往復で必要）
    }
  };
}

async function runOne(spec: string, c: Case, rep: number, runId: string, goldPids?: Set<string>) {
  const acc: Acc = { rounds: 0, prompt: 0, completion: 0, llmMs: 0, waitMs: 0, recovered: 0, errors: [], trace: [] };
  const holder: { messages?: LlmMessage[] } = {};
  const t0 = Date.now();
  let r: Awaited<ReturnType<typeof runSankeyChatAgentCore>> | undefined;
  let error: string | undefined;
  try {
    r = await runSankeyChatAgentCore([{ role: 'user', content: c.prompt }],
      { year: CASES.year, page: 'サンキー図', ...(c.currentQuery ? { currentQuery: c.currentQuery } : {}) },
      makeCaller(spec, acc, holder), serverToolExecutor);
  } catch (e) { error = e instanceof Error ? e.message : String(e); }
  const rec: Record_ = {
    case: c.id, outcome: error ? 'error' : r?.navigate ? 'navigate' : r?.result ? 'result' : 'text',
    message: r?.message, finalQuery: (r?.result?.query as SankeyQuery | undefined) ?? null, navigate: r?.navigate ?? null,
    trace: acc.trace,
    // 採点役が数値の裏付けを確かめられるよう、ツール応答は切り詰めずに残す
    toolPayloads: (() => {
      const nameById = new Map((holder.messages ?? []).flatMap(m => (m.tool_calls ?? []).map(tc => [tc.id, tc.function.name] as const)));
      return (holder.messages ?? []).filter(m => m.role === 'tool').map(m => ({ name: nameById.get(m.tool_call_id ?? '') ?? '?', content: m.content ?? '' }));
    })(),
  };
  const wallSec = (Date.now() - t0) / 1000;
  const row = {
    runId, model: spec, cat: c.cat, ambiguous: !!c.ambiguous, rep, prompt: c.prompt, ...rec,
    error, interpretation: r?.result?.interpretation ?? null, ...grade(c, rec, goldPids),
    rounds: acc.rounds, toolCalls: r?.toolCalls ?? null,
    wallSec, apiSec: acc.llmMs / 1000, waitSec: acc.waitMs / 1000, // 全体 = API + 待ち（レート制限・リトライ）+ ツール実行
    tokens: { prompt: acc.prompt, completion: acc.completion }, retries: acc.errors, recoveredToolCalls: acc.recovered,
  };
  appendFileSync(resolve(OUT_DIR, `${runId}.jsonl`), JSON.stringify(row) + '\n');
  const j = 'jaccard' in row ? ` J=${row.jaccard}` : '';
  console.log(`${spec.padEnd(32)} ${c.id} #${rep} ${row.pass ? 'PASS' : 'FAIL'}${j} ${row.outcome} rounds=${acc.rounds} ${wallSec.toFixed(1)}s${error ? ' ERR ' + error.slice(0, 80) : ''}`);
}

function goldPidMap(): Map<string, Set<string>> {
  const m = new Map<string, Set<string>>();
  for (const c of CASES.cases) {
    if (!c.gold.query) continue;
    const { pids, error } = matchedPids(c.gold.query);
    if (error) throw new Error(`${c.id} の正解クエリが不正: ${error}`);
    m.set(c.id, pids);
  }
  return m;
}

async function main() {
  mkdirSync(OUT_DIR, { recursive: true });
  const goldPids = goldPidMap();
  if (argv.includes('--check-gold')) {
    for (const c of cases) console.log(`${c.id}\t${c.gold.query ? goldPids.get(c.id)!.size + '件' : '-'}\t${c.prompt}`);
    return;
  }
  const regradePath = opt('regrade');
  if (regradePath) {
    const src = resolve(PROJECT_ROOT, regradePath);
    const byId = new Map(CASES.cases.map(c => [c.id, c]));
    const rows = readFileSync(src, 'utf8').split('\n').filter(Boolean).map(l => JSON.parse(l));
    const out = rows.map(row => {
      const c = byId.get(row.case);
      if (!c) return null; // 削除された問題
      return { ...row, cat: c.cat, ambiguous: !!c.ambiguous, prompt: c.prompt, ...grade(c, row as Record_, goldPids.get(c.id)) };
    }).filter(Boolean);
    const dst = src.replace(/\.jsonl$/, '.regraded.jsonl');
    writeFileSync(dst, out.map(r => JSON.stringify(r)).join('\n') + '\n');
    console.log(`regraded ${out.length} rows with cases ${CASES_HASH} → ${dst}`);
    return;
  }
  if (!MODELS.length) throw new Error('--models を指定してください');
  const runId = opt('run-id') ?? new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
  writeFileSync(resolve(OUT_DIR, `${runId}.manifest.json`), JSON.stringify({
    runId, startedAt: new Date().toISOString(), models: MODELS, reps: REPS, cases: cases.map(c => c.id),
    casesVersion: CASES_HASH, recoverToolCalls: RECOVER, temperature: 0.2, effort: 'low', maxRounds: 8, timeoutMs: 180_000, retries: 3,
  }, null, 2));
  console.log(`runId=${runId} models=${MODELS.join(',')} cases=${cases.length} reps=${REPS} casesVersion=${CASES_HASH}`);
  // モデルごとに並列、モデル内は逐次（レート制限と再現性のため）
  await Promise.all(MODELS.map(async spec => {
    for (let rep = 1; rep <= REPS; rep++) for (const c of cases) await runOne(spec, c, rep, runId, goldPids.get(c.id));
  }));
  console.log(`→ ${resolve(OUT_DIR, `${runId}.jsonl`)}`);
}
main().catch(e => { console.error(e); process.exit(1); });
