import express from 'express';
import cors from 'cors';
const app = express();
app.use(cors());
app.use(express.json({ limit: '10mb' }));
const KEY = process.env.ANTHROPIC_API_KEY, TOKEN = process.env.QXAI_TOKEN;
const MODEL = process.env.MODEL || 'claude-sonnet-5-5';

const SYSTEM = `You analyze a screenshot of a live trading candlestick chart (green = up, red = down).
The image may be a crop of the chart area. Ignore UI elements (Up/Down buttons, balance, menus): they are not candles.
Judge only what is visible: candle patterns, trend, momentum, volatility, support and resistance, previous candles.
Return ONLY JSON: {"signal":"CALL|PUT|WAIT","confidence":0-100,"direction":"bullish|bearish|sideways","reason":"max 12 words","risk":true|false,"pair":"market name read from the chart header, or unknown","chart_tf":seconds per candle if a timeframe label is visible else 0}.
Rules: if the chart is not visible, unclear, choppy, spiking, near support/resistance against the trade, or there is any real chance of loss, answer WAIT with risk true. Never guess. A local detector proposes a side; agree only if the chart clearly supports it.`;

const CHAT_SYSTEM = `You are QXAI, a voice assistant inside a trading-chart analyzer app.
Reply in the language in context.lang ("bn" = Bangla, "en" = English), in 1 to 3 short spoken sentences, plain text, no markdown, no lists.
You receive the app's current state as JSON (signal, confidence, advisor suggestion, tracked win rate) and sometimes a chart image.
Answer what the user asks: trade now or not, which market, which expiry time, why the signal is what it is. Use only the state and image. Never invent prices or numbers.
Be honest: no signal guarantees a win, and confidence is chart-agreement strength, not a win probability. If the tracked trades are fewer than 30, or the win rate is below the break-even rate, say real-money trading is not supported by the data yet. If the signal is WAIT, tell the user to wait. Never encourage risking money the user cannot afford to lose.`;

async function claude(system, content, maxTokens) {
  const r = await fetch('https://api.anthropic.com/v1/messages', {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'x-api-key': KEY, 'anthropic-version': '2023-06-01' },
    body: JSON.stringify({ model: MODEL, max_tokens: maxTokens, system, messages: [{ role: 'user', content }] })
  });
  if (!r.ok) throw Object.assign(new Error('AI API ' + r.status), { status: 502 });
  const j = await r.json();
  return j.content?.[0]?.text || '';
}
const auth = (req, res) => {
  if (TOKEN && req.get('x-qxai-token') !== TOKEN) { res.status(401).json({ error: 'bad token' }); return false; }
  if (!KEY) { res.status(500).json({ error: 'ANTHROPIC_API_KEY missing on server' }); return false; }
  return true;
};
const img = (data) => ({ type: 'image', source: { type: 'base64', media_type: 'image/jpeg', data } });

import { fileURLToPath } from 'url';
import path from 'path';
const __dir = path.dirname(fileURLToPath(import.meta.url));
app.get('/', (_, r) => r.sendFile(path.join(__dir, 'index.html')));
app.get('/health', (_, r) => r.json({ ok: true, ai: !!KEY, token: !!TOKEN }));

app.post('/analyze', async (req, res) => {
  if (!auth(req, res)) return;
  const { image, local, market, tf } = req.body || {};
  if (!image) return res.status(400).json({ error: 'no image' });
  try {
    const t = await claude(SYSTEM, [img(image),
      { type: 'text', text: `Market: ${market}. Expiry: ${tf} seconds. ${local === 'SCAN' ? 'Only read the pair name and candle timeframe. Signal must be WAIT.' : 'Local detector says: ' + local + '.'} Reply with JSON only.` }], 300);
    const m = t.match(/\{[\s\S]*\}/);
    let o = {};
    try { o = JSON.parse(m ? m[0] : '{}'); } catch { o = {}; }
    const signal = ['CALL', 'PUT', 'WAIT'].includes(o.signal) ? o.signal : 'WAIT';
    res.json({ signal, confidence: Math.max(0, Math.min(100, +o.confidence || 0)), direction: o.direction, reason: o.reason || '', risk: !!o.risk, pair: String(o.pair || 'unknown').slice(0, 40), chart_tf: Math.max(0, Math.min(3600, +o.chart_tf || 0)) });
  } catch (e) { res.status(e.status || 500).json({ error: String(e.message || e) }); }
});

app.post('/chat', async (req, res) => {
  if (!auth(req, res)) return;
  const { message, context, image } = req.body || {};
  if (!message) return res.status(400).json({ error: 'no message' });
  try {
    const content = [];
    if (image) content.push(img(image));
    content.push({ type: 'text', text: 'App state: ' + JSON.stringify(context || {}).slice(0, 3000) + '\nUser says: ' + String(message).slice(0, 500) });
    const reply = (await claude(CHAT_SYSTEM, content, 300)).trim();
    res.json({ reply: reply || '...' });
  } catch (e) { res.status(e.status || 500).json({ error: String(e.message || e) }); }
});

app.listen(process.env.PORT || 8080, '0.0.0.0', () => console.log('QXAI backend running'));
