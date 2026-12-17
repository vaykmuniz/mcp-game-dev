import fs from 'node:fs';

const output = fs.readFileSync(0, 'utf8');
const messages = output.split(/\r?\n/).filter(Boolean).map((line) => {
  try { return JSON.parse(line); } catch { return null; }
}).filter(Boolean);
const initialized = messages.find((message) => message.id === 1)?.result;
const toolsResult = messages.find((message) => message.id === 2)?.result;
if (!initialized || !toolsResult) throw new Error(`Pixelbolt MCP handshake/discovery was incomplete: ${output.slice(0, 500)}`);
const names = (toolsResult.tools || []).map((tool) => tool.name);
if (!names.includes('pixel_help') || !names.includes('pixel_render')) throw new Error(`Expected Pixelbolt tools were not discovered: ${names.join(', ')}`);
console.log(`Pixelbolt MCP ready (${initialized.serverInfo?.version || 'version not reported'}); discovered ${names.length} tools: ${names.join(', ')}`);
