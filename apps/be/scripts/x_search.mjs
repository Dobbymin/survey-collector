#!/usr/bin/env node
/**
 * Read-only X search wrapper using XActions Scraper.searchTweets (SearchMode.Latest).
 * Outputs a single JSON object to stdout and never prints session secrets.
 */

import path from 'node:path';
import { parseArgs } from 'node:util';

const XACTIONS_SRC = `${process.env.XACTIONS_DIR || '/root/xactions-tooling'}/node_modules/xactions/src`;
const { Scraper, SearchMode } = await import(`${XACTIONS_SRC}/client/index.js`);
const { fetchWithDispatcher, withHttp2 } = await import(`${XACTIONS_SRC}/utils/http2.js`);
const { loadSavedSession, sessionDir } = await import(`${XACTIONS_SRC}/utils/savedSession.js`);

const DEFAULT_LIMIT = 10;
const MAX_LIMIT = 100;

function redactSecrets(text) {
  return String(text || 'Unknown error')
    .replace(/(auth_token|ct0)=[^;\s"']+/gi, '$1=[REDACTED]')
    .replace(/(bearer\s+)[A-Za-z0-9%._-]+/gi, '$1[REDACTED]');
}

function writeResultAndExit(payload, exitCode) {
  process.stdout.write(`${JSON.stringify(payload)}\n`, () => {
    process.exit(exitCode);
  });
}

function parseCliArgs(argv) {
  const { values, positionals } = parseArgs({
    args: argv,
    options: {
      limit: { type: 'string', short: 'l' },
      user: { type: 'string', short: 'u' },
      following: { type: 'boolean', short: 'f' },
    },
    allowPositionals: true,
    strict: true,
  });

  if (values.user && values.following) {
    throw new Error('Cannot combine --user and --following');
  }

  let mode = 'search';
  let target = '';
  let positionalLimit;

  if (values.following) {
    if (positionals.length > 1) {
      throw new Error('Usage: x_search.mjs --following [limit] | --limit <1..100>');
    }
    mode = 'following';
    positionalLimit = positionals[0];
  } else if (values.user !== undefined) {
    if (positionals.length > 1) {
      throw new Error('Usage: x_search.mjs --user <username> [limit] | --limit <1..100>');
    }
    target = values.user.trim().replace(/^@+/, '');
    if (!target) {
      throw new Error('Username must be a non-empty string');
    }
    mode = 'user';
    positionalLimit = positionals[0];
  } else {
    const maxPositionals = values.limit !== undefined ? 1 : 2;
    if (positionals.length === 0 || positionals.length > maxPositionals) {
      throw new Error('Usage: x_search.mjs <query> [limit] | --limit <1..100>');
    }
    target = positionals[0].trim();
    if (!target) {
      throw new Error('Query must be a non-empty string');
    }
    positionalLimit = positionals[1];
  }

  const rawLimit = values.limit ?? positionalLimit;
  if (rawLimit === undefined) {
    return { mode, target, limit: DEFAULT_LIMIT };
  }
  if (!/^\d+$/.test(String(rawLimit).trim())) {
    throw new Error(`Invalid limit "${rawLimit}": must be an integer between 1 and ${MAX_LIMIT}`);
  }
  const limit = Number(rawLimit);
  if (limit < 1 || limit > MAX_LIMIT) {
    throw new Error(`Invalid limit ${limit}: must be between 1 and ${MAX_LIMIT}`);
  }
  return { mode, target, limit };
}

async function loadSession(scraper) {
  if (!process.env.XACTIONS_SESSION_COOKIE) {
    const cookiePath = path.join(sessionDir(), 'cookies.json');
    try {
      await scraper.loadCookies(cookiePath);
    } catch (err) {
      if (err?.code !== 'ENOENT') throw err;
    }
  }

  if (!(await scraper.isLoggedIn())) {
    const saved = await loadSavedSession();
    if (saved?.authToken) {
      const parts = [`auth_token=${saved.authToken}`];
      if (saved.ct0) parts.push(`ct0=${saved.ct0}`);
      await scraper.setCookies(parts.join('; '));
    }
  }

  const cookies = await scraper.getCookies();
  const names = new Set(cookies.filter((c) => c.value).map((c) => c.name));
  if (!names.has('auth_token') || !names.has('ct0')) {
    throw new Error('Valid X session (auth_token and ct0) not found in XActions session store');
  }
}

// The `twid` session cookie ("u=<id>") already holds the logged-in account id.
// Reading it avoids scraper.me() -> UserByRestId, which X's Cloudflare edge answers
// with a 403 challenge page (HTML) from this server while every other operation,
// including Following, keeps returning 200 on the same session.
async function loggedInUserId(scraper) {
  const twid = (await scraper.getCookies()).find((c) => c.name === 'twid')?.value || '';
  const id = decodeURIComponent(twid).replace(/^"?u=/, '').replace(/"$/, '');
  if (/^\d+$/.test(id)) return id;
  return (await scraper.me()).id;
}

async function searchFetch(url, init = {}) {
  const req = await withHttp2({ ...init }, globalThis.fetch);
  const res = await fetchWithDispatcher(globalThis.fetch, url, req);
  // X returns HTTP 200 with GraphQL errors (e.g. ProductDisabled) when a session is rejected;
  // Scraper.searchTweets ignores body.errors, so surface them when no timeline is returned.
  if (res.ok && String(url).includes('/SearchTimeline')) {
    const body = await res.clone().json().catch(() => null);
    const hasTimeline = Boolean(body?.data?.search_by_raw_query?.search_timeline?.timeline);
    if (!hasTimeline && Array.isArray(body?.errors) && body.errors.length > 0) {
      const msg = body.errors.map((e) => e?.message).filter(Boolean).join('; ') || 'SearchTimeline GraphQL error';
      const err = new Error(msg);
      err.httpStatus = res.status;
      throw err;
    }
  }
  return res;
}

async function main() {
  const { mode, target, limit } = parseCliArgs(process.argv.slice(2));
  const scraper = new Scraper({ fetch: searchFetch });
  await loadSession(scraper);

  if (mode === 'following') {
    const accounts = [];
    for await (const profile of scraper.getFollowing(await loggedInUserId(scraper), limit)) {
      if (profile?.username) accounts.push(profile.username);
      if (accounts.length >= limit) break;
    }
    writeResultAndExit({ ok: true, accounts }, 0);
    return;
  }

  const items = [];
  const iter =
    mode === 'user'
      ? scraper.getTweetsAndReplies(target, limit)
      : scraper.searchTweets(target, limit, SearchMode.Latest);
  for await (const tweet of iter) {
    items.push(tweet);
    if (items.length >= limit) break;
  }
  writeResultAndExit({ ok: true, items }, 0);
}

main().catch((err) => {
  const status = err?.httpStatus ?? err?.status ?? null;
  writeResultAndExit(
    {
      ok: false,
      error: redactSecrets(err?.message || String(err)),
      status,
    },
    1,
  );
});
