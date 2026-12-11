// gpt-consult 站点状态探针（无窗口）
// 作用：用已登录的 profile 打开站点，在页内 fetch /backend-api/models 与用户设置，
//       判断「登录态是否有效 / Gemini 系列是否在目录里 / 默认模型是什么」，写出机器可读状态。
// 不做任何 PATCH，不改账号设置，不发消息。
// 用法: node probe_site_status.mjs [--out <json>] [--log <jsonl>] [--timeout 45000]

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('E:/py/浏览器MCP/node_modules/playwright');

const PROFILE = 'E:\\py\\浏览器MCP\\profile';
const SITE = 'https://share.zhangsan.cool/';
const SKILL = 'E:\\DSH_Skills\\gpt-consult';
const OUT = arg('--out', path.join(SKILL, 'state', 'site-status.json'));
const LOG = arg('--log', path.join(SKILL, 'state', 'probe-log.jsonl'));
const TIMEOUT = Number(arg('--timeout', '45000'));

function arg(name, def) {
  const i = process.argv.indexOf(name);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : def;
}
function nowIso() {
  const d = new Date();
  const off = -d.getTimezoneOffset();
  const s = new Date(d.getTime() + off * 60000).toISOString().slice(0, 19).replace('T', ' ');
  return `${s}${off >= 0 ? '+' : '-'}${String(Math.floor(Math.abs(off) / 60)).padStart(2, '0')}:${String(Math.abs(off) % 60).padStart(2, '0')}`;
}
function ensureDir(p) { fs.mkdirSync(path.dirname(p), { recursive: true }); }

const status = {
  checked_at: nowIso(),
  site: SITE,
  login_ok: false,
  default_model_slug: null,
  gemini: { present: false, slugs: [], titles: [] },
  model_count: 0,
  verdict: 'unknown',
  error: null,
};

let ctx = null;
try {
  ctx = await chromium.launchPersistentContext(PROFILE, {
    channel: 'chrome',
    headless: true,
    viewport: { width: 1280, height: 900 },
    args: ['--disable-blink-features=AutomationControlled'],
  });
  const page = ctx.pages()[0] || (await ctx.newPage());
  await page.goto(SITE, { waitUntil: 'domcontentloaded', timeout: TIMEOUT });
  await page.waitForTimeout(1500);

  const url = page.url();
  const bodyText = (await page.evaluate(() => document.body?.innerText || '')).slice(0, 400);
  const needsLogin = /\/auth|\/login|signin/i.test(url) || /登录|Sign in|Log in/i.test(bodyText);

  if (needsLogin) {
    status.verdict = 'login_required';
    status.error = `redirected to ${url}`;
  } else {
    const probe = await page.evaluate(async () => {
      const get = async (u) => {
        try {
          const r = await fetch(u, { headers: { accept: 'application/json' }, credentials: 'include' });
          const t = await r.text();
          return { ok: r.ok, status: r.status, body: t };
        } catch (e) { return { ok: false, status: 0, body: String(e) }; }
      };
      return {
        models: await get('/backend-api/models'),
        settings: await get('/backend-api/settings/user_last_used_model_config'),
      };
    });

    if (probe.models.ok) {
      let data = null;
      try { data = JSON.parse(probe.models.body); } catch { /* keep null */ }
      const raw = probe.models.body;
      // 先按通用 slug 词元切分再过滤：slug 可能以 gemini- 开头（如 gemini-4-hydrogen），
      // 用 "?gemini" 形式的正则会把开头那种漏掉（2026-12-05 实测踩过）。
      const tokens = [...new Set((raw.match(/[a-z0-9][a-z0-9._-]{2,}/gi) || []))];
      const slugs = tokens.filter((t) => /gemini/i.test(t));
      status.gemini.slugs = slugs;
      status.gemini.present = slugs.length > 0;
      if (data && typeof data === 'object') {
        const list = data.models || data.items || data.data || [];
        status.model_count = Array.isArray(list) ? list.length : 0;
        status.default_model_slug = data.default_model_slug || data.defaultModelSlug || null;
        if (Array.isArray(list)) {
          status.models = [];
          for (const m of list) {
            const slug = m.slug || m.id || '';
            const title = m.title || m.name || '';
            status.models.push({ slug, title });
            if (/gemini/i.test(slug) || /gemini/i.test(title)) status.gemini.titles.push(title || slug);
          }
          if (!status.gemini.present && status.gemini.titles.length) status.gemini.present = true;
        }
      }
      status.login_ok = true;
    } else if (probe.models.status === 401 || probe.models.status === 403) {
      status.verdict = 'login_required';
      status.error = `models HTTP ${probe.models.status}`;
    } else {
      status.error = `models HTTP ${probe.models.status}`;
    }

    if (!status.default_model_slug) {
      try {
        const s = JSON.parse(probe.settings.body);
        status.default_model_slug = s.model_slug || s.slug || null;
      } catch { /* ignore */ }
    }

    if (status.login_ok) {
      status.verdict = status.gemini.present ? 'gemini_listed' : 'gemini_absent';
    } else if (status.verdict === 'unknown') {
      status.verdict = 'probe_failed';
    }
  }
} catch (e) {
  status.verdict = 'probe_failed';
  status.error = String(e && e.message ? e.message : e).slice(0, 400);
} finally {
  if (ctx) { try { await ctx.close(); } catch { /* ignore */ } }
}

ensureDir(OUT);
fs.writeFileSync(OUT, JSON.stringify(status, null, 2) + '\n', 'utf8');
ensureDir(LOG);
fs.appendFileSync(LOG, JSON.stringify({ at: status.checked_at, verdict: status.verdict, gemini: status.gemini.present, default: status.default_model_slug, error: status.error }) + '\n', 'utf8');
console.log(JSON.stringify(status, null, 2));
