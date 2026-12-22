import React, { useEffect, useMemo, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'
import './overrides.css'

const stages = [
  { id: 'generate', label: 'Gerar sprite', short: '01', tool: 'generate_sprite', description: 'O modelo interpreta seu prompt e cria a imagem original.', model: true },
  { id: 'refine', label: 'Refinar sprite', short: '02', tool: 'edit_sprite', description: 'Envie um novo prompt para editar a imagem anterior. Essa etapa pode ser pulada.', model: true },
  { id: 'grid', label: 'Ajustar grade', short: '03', tool: 'normalize_pixel_grid', description: 'Detecta a grade e reduz a imagem para as dimensões finais.' },
  { id: 'background', label: 'Tratar fundo', short: '04', tool: 'remove_background', description: 'Remove o fundo plano conectado às bordas. Confira o recorte antes de continuar.' },
  { id: 'workflow', label: 'Próxima criação', short: '05', tool: 'choose_workflow', description: 'Escolha o próximo fluxo para o sprite finalizado.' },
]
const animationStages = [
  { id: 'animation-batch', label: 'Spritesheet · 4 poses', short: '06', action: 'batch', description: 'Gera caminhada e acting de frente e de costas, e monta os quadros numa spritesheet.' },
]
const animationFrames = [
  { label: 'Caminhada · frente', prompt: 'strict front view, dynamic walking cycle frame, left leg stepping forward and right arm swinging forward, opposite arm back, visible separation between legs, body clearly mid-stride' },
  { label: 'Caminhada · costas', prompt: 'strict rear view, dynamic walking cycle frame, right leg stepping forward and left arm swinging forward, opposite arm back, visible back of head and torso, body clearly mid-stride' },
  { label: 'Acting · frente', prompt: 'strict front view, expressive heroic acting pose, one arm raised in a confident protective gesture and the other arm bent, clear change from a neutral standing pose' },
  { label: 'Acting · costas', prompt: 'strict rear view, expressive heroic acting pose, one arm raised and the other arm bent, clearly visible nape, shoulders and back, clear change from a neutral standing pose' },
]

function extractResult(payload) {
  const content = payload?.result?.content || payload?.content || []
  const block = content.find((item) => item.type === 'text')
  if (block) {
    try { return JSON.parse(block.text) } catch { return { message: block.text } }
  }
  return payload?.result ?? payload
}

async function callMcp(method, params = {}, endpoint = '/mcp') {
  const headers = { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' }
  // SDXL may take several minutes on local hardware. Keep the request alive,
  // but report a useful timeout instead of leaving the UI pending forever.
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 35 * 60 * 1000)
  try {
    const initialize = await fetch(endpoint, {
      method: 'POST', headers, signal: controller.signal,
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'initialize', params: { protocolVersion: '2025-03-26', capabilities: {}, clientInfo: { name: 'pixel-workflow-ui', version: '1.0.0' } } }),
    })
    if (!initialize.ok) throw new Error(`MCP respondeu ${initialize.status}. Confirme se o Pixel Art XL está ativo em 127.0.0.1:8766.`)
    const protocol = initialize.headers.get('mcp-protocol-version') || '2025-03-26'
    const sessionId = initialize.headers.get('mcp-session-id')
    const sessionHeaders = { ...headers, 'MCP-Protocol-Version': protocol }
    if (sessionId) sessionHeaders['MCP-Session-Id'] = sessionId
    const read = async (response) => {
      const raw = await response.text()
      const events = raw.split(/\r?\n\r?\n/).map((event) => {
        const data = event.split(/\r?\n/).filter((line) => line.startsWith('data:')).map((line) => line.slice(5).trim()).join('\n')
        if (!data) return null
        try { return JSON.parse(data) } catch { return null }
      }).filter(Boolean)
      let json = events.slice().reverse().find((event) => event.result !== undefined || event.error)
      if (!json) {
        try { json = JSON.parse(raw) } catch { throw new Error(raw || 'Resposta MCP vazia.') }
      }
      if (json.error) throw new Error(json.error.message || JSON.stringify(json.error))
      if (json.result?.isError) {
        const detail = json.result.content?.map((x) => x.text).filter(Boolean).join('\n') || 'A ferramenta MCP encontrou um erro.'
        throw Object.assign(new Error('O servidor não conseguiu concluir esta etapa.'), { detail })
      }
      return json.result?.structuredContent ?? extractResult(json)
    }
    await read(initialize)
    const initialized = await fetch(endpoint, {
      method: 'POST', headers: sessionHeaders, signal: controller.signal,
      body: JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }),
    })
    if (!initialized.ok) throw new Error(`Falha ao iniciar sessão MCP (HTTP ${initialized.status}).`)
    const response = await fetch(endpoint, {
      method: 'POST', headers: sessionHeaders, signal: controller.signal,
      body: JSON.stringify({ jsonrpc: '2.0', id: Date.now(), method, params }),
    })
    if (!response.ok) {
      const detail = await response.text()
      throw new Error(`Falha ao chamar ${method} (HTTP ${response.status})${detail ? `: ${detail.slice(0, 500)}` : '.'}`)
    }
    return await read(response)
  } catch (error) {
    if (error.name === 'AbortError') {
      throw new Error('A geração excedeu o limite de 35 minutos. Confira o log do Pixel Art XL e tente novamente.')
    }
    if (error instanceof TypeError) {
      throw new Error('Não foi possível conectar ao Pixel Art XL pelo frontend. Confirme que o Vite e o MCP estão ativos.')
    }
    throw error
  } finally {
    window.clearTimeout(timeout)
  }
}

async function callTool(name, args, endpoint = '/mcp') {
  const result = await callMcp('tools/call', { name, arguments: args }, endpoint)
  if (result?.isError) {
    const detail = result.content?.map((item) => item.text).filter(Boolean).join('\n') || 'A ferramenta MCP encontrou um erro.'
    throw Object.assign(new Error('O servidor não conseguiu concluir esta etapa.'), { detail })
  }
  return result
}

const ACTIVE_JOB_KEY = 'pixel-workflow-active-job'

async function waitForSpriteJob(jobId) {
  while (true) {
    const job = await callTool('get_sprite_job', { job_id: jobId })
    if (job.status === 'completed') return job.result
    if (job.status === 'failed' || job.status === 'interrupted') {
      throw Object.assign(new Error(job.error || `A geração terminou com status ${job.status}.`), { terminal: true })
    }
    await new Promise((resolve) => window.setTimeout(resolve, 2000))
  }
}

function App() {
  const [step, setStep] = useState(0)
  const [prompt, setPrompt] = useState('')
  const [busy, setBusy] = useState(false)
  const [elapsedSeconds, setElapsedSeconds] = useState(0)
  const [error, setError] = useState('')
  const [errorDetails, setErrorDetails] = useState('')
  const [events, setEvents] = useState([])
  const [workflow, setWorkflow] = useState('')
  const [mcpConnected, setMcpConnected] = useState(null)
  const [params, setParams] = useState({ width: 64, height: 64, negative: 'fundo detalhado, texto, marca d’água, múltiplos personagens', seed: '' })
  useEffect(() => {
    let active = true
    const checkConnection = () => callMcp('tools/list').then((result) => {
      if (active) setMcpConnected(Array.isArray(result?.tools))
    }).catch(() => { if (active) setMcpConnected(false) })
    checkConnection()
    const timer = window.setInterval(checkConnection, 15000)
    return () => { active = false; window.clearInterval(timer) }
  }, [])
  useEffect(() => {
    if (!busy) return undefined
    const timer = window.setInterval(() => setElapsedSeconds((seconds) => seconds + 1), 1000)
    return () => window.clearInterval(timer)
  }, [busy])
  useEffect(() => {
    let active = true
    let saved
    try { saved = JSON.parse(window.localStorage.getItem(ACTIVE_JOB_KEY) || 'null') } catch { saved = null }
    if (!saved?.jobId) return () => { active = false }
    setBusy(true)
    setElapsedSeconds(Math.max(0, Math.floor((Date.now() - saved.createdAt) / 1000)))
    waitForSpriteJob(saved.jobId).then((result) => {
      if (!active) return
      const path = result?.path || result?.output_path
      if (!path) throw new Error('A geração terminou sem caminho de saída.')
      const previousEvents = saved.priorEvents || []
      setEvents([...previousEvents.slice(0, saved.step), { ...result, path, inputPath: previousEvents[saved.step - 1]?.path, prompt: saved.prompt || '', key: Date.now() }])
      setStep(saved.step + 1)
      window.localStorage.removeItem(ACTIVE_JOB_KEY)
    }).catch((error) => {
      if (!active) return
      setError(error.message || String(error))
      if (error.terminal) window.localStorage.removeItem(ACTIVE_JOB_KEY)
    }).finally(() => { if (active) setBusy(false) })
    return () => { active = false }
  }, [])
  const selectedStages = workflow === 'animation' ? animationStages : workflow === 'tiles' ? [{ id: 'tiles', label: 'Gerar tiles', short: '06', action: 'tiles' }] : []
  const allStages = [...stages, ...selectedStages]
  const active = allStages[step]
  const current = events[step]
  const previous = events[step - 1]
  // Always keep the most relevant sprite in the preview: the current stage's
  // output, or its input while the stage is pending/running.
  const previewEvent = current || events.slice(0, step).filter(Boolean).at(-1)
  const previewPath = previewEvent?.path
  const imageSrc = useMemo(() => previewPath ? `/asset?path=${encodeURIComponent(previewPath)}&v=${previewEvent?.key || 0}` : '', [previewPath, previewEvent?.key])

  async function advance() {
    setBusy(true); setElapsedSeconds(0); setError(''); setErrorDetails('')
    try {
      let result
      if (active.id === 'generate') {
        if (!prompt.trim()) throw new Error('Escreva um prompt para gerar o primeiro sprite.')
        const request = { prompt: prompt.trim(), negative_prompt: params.negative || undefined, width: Number(params.width), height: Number(params.height), seed: params.seed ? Number(params.seed) : undefined, asset_type: 'sprite', postprocess: false }
        const job = await callTool('start_sprite_job', request)
        window.localStorage.setItem(ACTIVE_JOB_KEY, JSON.stringify({ jobId: job.job_id, prompt: prompt.trim(), step, priorEvents: events, createdAt: Date.now() }))
        result = await waitForSpriteJob(job.job_id)
        window.localStorage.removeItem(ACTIVE_JOB_KEY)
      } else if (active.id === 'refine') {
        if (!previous?.path) throw new Error('Gere um sprite antes de iniciar o refinamento.')
        if (!prompt.trim()) throw new Error('Escreva o que deseja alterar, ou use “Pular refinamento”.')
        const job = await callTool('start_edit_sprite_job', { source: previous.path, prompt: prompt.trim(), width: Number(params.width), height: Number(params.height), seed: params.seed ? Number(params.seed) : undefined, asset_type: 'sprite', postprocess: false })
        window.localStorage.setItem(ACTIVE_JOB_KEY, JSON.stringify({ jobId: job.job_id, prompt: prompt.trim(), step, priorEvents: events, createdAt: Date.now() }))
        result = await waitForSpriteJob(job.job_id)
        window.localStorage.removeItem(ACTIVE_JOB_KEY)
      } else if (active.id === 'workflow') {
        if (!workflow) throw new Error('Escolha entre spritesheet do personagem ou tiles.')
        setStep(step + 1)
        return
      } else if (active.id === 'tiles') {
        if (!prompt.trim()) throw new Error('Descreva o tileset que deseja gerar.')
        const job = await callTool('start_sprite_job', { prompt: prompt.trim(), width: Number(params.width), height: Number(params.height), seed: params.seed ? Number(params.seed) : undefined, asset_type: 'tile', postprocess: false })
        result = await waitForSpriteJob(job.job_id)
      } else if (active.id === 'animation-batch') {
        const base = events[3]
        if (!base?.path) throw new Error('O sprite tratado da etapa inicial não está disponível.')
        const paths = []
        const frameResults = []
        for (let index = 0; index < animationFrames.length; index++) {
          const frame = animationFrames[index]
          const posePrompt = prompt.trim()
          const promptText = `Keep the same character identity, face or hair design, outfit, materials, colors and pixel scale as the reference. Full body, centered, entire silhouette visible, transparent background, exactly one character. ${frame.prompt}. ${posePrompt}`
          const job = await callTool('start_edit_sprite_job', {
            source: base.path, prompt: promptText,
            negative_prompt: `${params.negative || ''}, unchanged pose, static standing pose, same pose as reference, multiple characters, extra limbs`,
            strength: 0.72, width: Number(params.width), height: Number(params.height),
            seed: params.seed ? Number(params.seed) + index : undefined, asset_type: 'sprite', postprocess: false,
            output_path: `outputs/character-poses-${Date.now()}-${index + 1}.png`,
          })
          const frameResult = await waitForSpriteJob(job.job_id)
          if (!frameResult?.path) throw new Error(`A geração falhou em “${frame.label}”.`)
          paths.push(frameResult.path)
          frameResults.push({ ...frameResult, label: frame.label })
        }
        await assembleAnimationSheet(paths)
        result = { path: `${animationSheetId}.png`, width: Number(params.width), height: Number(params.height) * paths.length, frames: frameResults, note: 'Quatro poses geradas em uma única ação e reunidas em spritesheet. A força img2img foi elevada para alterar a pose preservando a identidade.' }
      } else {
        if (!previous?.path) throw new Error('Gere ou restaure o resultado da etapa anterior antes de avançar.')
        if (active.id === 'grid') {
          result = await callTool('normalize_pixel_grid', { source: previous.path, width: Number(params.width), height: Number(params.height) })
        } else {
          result = await callTool('remove_background', { source: previous.path })
        }
      }
      const data = result?.structuredContent ?? result
      if (data?.isError) throw new Error(data.content?.map((x) => x.text).join('\n') || 'A ferramenta MCP retornou um erro.')
      const path = data?.path || data?.result?.path || data?.output_path
      if (!path) throw new Error(`A etapa terminou sem caminho de saída. Resposta: ${JSON.stringify(data).slice(0, 500)}`)
      setEvents((all) => { const next = all.slice(0, step); next[step] = { ...data, path, inputPath: previous?.path, prompt: prompt.trim(), key: Date.now() }; return next })
      setPrompt('')
      if (step < allStages.length - 1) setStep(step + 1)
    } catch (e) { setError(e.message || String(e)); setErrorDetails(e.detail || '') }
    finally { setBusy(false) }
  }

  let animationSheetId = ''
  async function assembleAnimationSheet(paths) {
    const sheetId = `outputs/character-${Date.now()}`
    animationSheetId = sheetId
    const aseFile = `${sheetId}.aseprite`
    await callTool('create_canvas', { filename: aseFile, width: Number(params.width), height: Number(params.height) }, '/aseprite')
    if (paths.length < 4) throw new Error('Não foi possível reunir os quatro quadros para montar o spritesheet.')
    for (let i = 0; i < paths.length; i++) {
      if (i > 0) await callTool('add_frame', { filename: aseFile }, '/aseprite')
      await callTool('import_image_as_layer', { filename: aseFile, image_path: paths[i], layer_name: 'Character', frame_index: i + 1 }, '/aseprite')
    }
    await callTool('export_spritesheet', { filename: aseFile, output_filename: `${sheetId}.png`, data_filename: `${sheetId}.json`, sheet_type: 'rows', list_tags: true }, '/aseprite')
    setEvents((all) => {
      const next = all.slice()
      next[step] = { ...next[step], path: `${sheetId}.png`, key: Date.now(), note: 'Spritesheet exportado pelo Aseprite MCP. Os quatro quadros também estão disponíveis nas etapas anteriores.' }
      return next
    })
  }

  const fileName = current?.path?.split('/').pop()
  async function skipRefinement() {
    if (!previous?.path) return
    setEvents((all) => { const next = all.slice(0, step); next[step] = { ...previous, inputPath: previous.path, prompt: '', skipped: true, key: Date.now() }; return next })
    setPrompt(''); setError(''); setStep(step + 1)
  }
  return <div className="app-shell">
    <header className="topbar"><a className="brand" href="#"><span className="brand-mark">▧</span><span>PIXEL<span className="brand-dim">/</span>FLOW</span></a><div className={`service ${mcpConnected === false ? 'service-offline' : ''}`} title={mcpConnected ? 'MCP conectado em 127.0.0.1:8766' : mcpConnected === false ? 'MCP indisponível em 127.0.0.1:8766' : 'Verificando conexão com o MCP'}><span className="service-dot"/>{mcpConnected === true ? 'Pixel Art XL' : mcpConnected === false ? 'MCP desconectado' : 'Conectando ao MCP'} <span className="service-divider">·</span> local</div></header>
    <main className="layout">
      <aside className="sidebar"><div className="eyebrow">WORKSPACE / LOCAL</div><h1>Pixel<br/>workflow<span className="accent">.</span></h1><p className="side-copy">Gere, revise e monte os assets num fluxo só.</p><div className="step-list">{allStages.map((s, i) => <button key={s.id} className={`step-item ${i === step ? 'active' : ''} ${events[i] ? 'complete' : ''}`} onClick={() => { if (i <= step || events[i]) { setStep(i); setError('') } }}><span className="step-number">{events[i] ? '✓' : s.short}</span><span className="step-name">{s.label}</span><span className="step-state">{i === step ? 'ATUAL' : events[i] ? 'FEITO' : 'PENDENTE'}</span></button>)}</div><div className="sidebar-footer"><span className="mini-led"/> SEU MODELO, SUA MÁQUINA</div></aside>
      <section className="workspace"><div className="heading-row"><div><div className="eyebrow">ETAPA {active.short} <span className="muted">/ 0{stages.length}</span></div><h2>{active.label}</h2><p>{active.description}</p></div><div className="stage-counter">{String(step + 1).padStart(2, '0')}<span> — 0{allStages.length}</span></div></div>
        <div className="work-grid"><section className="editor card">{active.id === 'workflow' ? <><div className="card-top"><span className="tiny-label">ESCOLHA O PRÓXIMO FLUXO</span><span className="optional">APÓS O SPRITE BASE</span></div><div className="workflow-options"><button className={`workflow-option ${workflow === 'animation' ? 'selected' : ''}`} onClick={() => setWorkflow('animation')}><b>Spritesheet do personagem</b><span>Caminhada e acting, frente e costas</span><i>4 quadros · Aseprite</i></button><button className={`workflow-option ${workflow === 'tiles' ? 'selected' : ''}`} onClick={() => setWorkflow('tiles')}><b>Gerar tiles</b><span>Crie um tile ou elemento de cenário</span><i>PNG · Pixel Art XL</i></button></div></> : active.model || active.id === 'tiles' || animationStages.some((item) => item.id === active.id) ? <><div className="card-top"><div><span className="tiny-label">INSTRUÇÃO PARA O MODELO</span><span className="optional">{active.id === 'generate' || active.id === 'tiles' ? 'OBRIGATÓRIO' : 'OPCIONAL'}</span></div><span className="char-count">{prompt.length.toString().padStart(3, '0')}</span></div><textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder={active.id === 'generate' ? 'Ex.: guerreira bárbara de corpo inteiro, pose firme, cabelo ruivo…' : active.id === 'tiles' ? 'Ex.: tileset de masmorra com chão de pedra, paredes e cantos…' : `Instruções adicionais para ${active.label.toLowerCase()} (opcional)`} disabled={busy} /><div className="prompt-hint"><span>↳</span> {animationStages.some((item) => item.id === active.id) ? 'A imagem base é usada para preservar personagem, paleta e escala.' : active.id === 'tiles' ? 'Descreva o tema e os elementos do tileset.' : 'Descreva sujeito, pose, materiais e o que precisa ficar legível.'}</div></> : <><div className="card-top"><span className="tiny-label">PÓS-PROCESSAMENTO</span><span className="optional">AUTOMÁTICO</span></div><div className="processing-info"><span className="processing-icon">{active.id === 'grid' ? '▦' : '◌'}</span><div><b>{active.id === 'grid' ? `${params.width} × ${params.height} pixels` : 'Fundo plano conectado'}</b><p>{active.id === 'grid' ? 'Amostra a grade detectada e normaliza a imagem para as dimensões finais.' : 'Detecta e limpa pixels do fundo que tocam a borda do sprite.'}</p></div></div><div className="prompt-hint"><span>↳</span> Esta etapa não usa prompt. Se o resultado precisar de alteração, volte ao refinamento.</div></>}
          <div className="settings"><div className="field"><label>GRADE FINAL</label><div className="dimension-inputs"><input type="number" min="16" max="256" value={params.width} onChange={(e) => setParams({ ...params, width: e.target.value })}/><span>×</span><input type="number" min="16" max="256" value={params.height} onChange={(e) => setParams({ ...params, height: e.target.value })}/><span className="px-label">PX</span></div></div><div className="field seed-field"><label>SEED <span>OPCIONAL</span></label><input type="number" placeholder="Aleatória" value={params.seed} onChange={(e) => setParams({ ...params, seed: e.target.value })}/></div></div>
          {step === 0 && <details className="advanced"><summary>NEGATIVE PROMPT <span>EDITAR</span></summary><textarea className="negative-input" value={params.negative} onChange={(e) => setParams({ ...params, negative: e.target.value })}/></details>}
          {error && <div className="error-box" role="alert" aria-live="assertive"><span>!</span><div><b>Não foi possível avançar</b><p>{error}</p>{errorDetails && <pre>{errorDetails}</pre>}</div></div>}
          <div className="action-row"><button className="advance-button" disabled={busy} onClick={advance}><span>{busy ? <span className="spinner"/> : step === allStages.length - 1 ? '✓' : '↗'}</span>{busy ? `GERANDO… ${Math.floor(elapsedSeconds / 60)}m ${String(elapsedSeconds % 60).padStart(2, '0')}s` : active.id === 'animation-batch' ? 'GERAR 4 POSES E SPRITESHEET' : step === allStages.length - 1 ? 'EXECUTAR ETAPA' : active.id === 'workflow' ? 'CONTINUAR' : 'EXECUTAR E AVANÇAR'}<span className="button-arrow">→</span></button>{active.id === 'refine' && <button className="skip-button" disabled={busy} onClick={skipRefinement}>PULAR REFINAMENTO →</button>}<span className="local-note"><span className="mini-led"/> PROCESSAMENTO LOCAL</span></div>
        </section>
        <section className="preview card"><div className="preview-head"><div><span className="tiny-label">INSPEÇÃO VISUAL</span><div className="preview-title">{previewPath?.split('/').pop() || 'Aguardando resultado'}</div></div><span className={`status-tag ${previewEvent ? 'ready' : ''}`}><i/> {current ? (busy ? 'PROCESSANDO' : 'GERADO') : previewEvent ? 'ENTRADA' : busy ? 'PROCESSANDO' : 'SEM IMAGEM'}</span></div><div className="preview-stage"><div className="checkerboard"/>{previewEvent && imageSrc ? <img src={imageSrc} alt={`${current ? 'Resultado' : 'Sprite de entrada'} da etapa: ${active.label}`} className="sprite-image"/> : <div className="empty-preview"><div className="empty-icon">▧</div><span>{busy ? 'GERANDO SPRITE…' : 'SEU SPRITE APARECE AQUI'}</span></div>}<div className="canvas-badge">{previewEvent ? `${previewEvent.width || params.width} × ${previewEvent.height || params.height}` : `${params.width} × ${params.height}`} PX</div></div><div className="preview-meta"><span><i className="meta-dot"/> {current ? `ETAPA ${active.short} · RESULTADO` : previewEvent ? `ETAPA ${stages[step - 1]?.short} · ENTRADA` : busy ? `ETAPA ${active.short} · EM ANDAMENTO` : 'A PRÉVIA SURGE APÓS A EXECUÇÃO'}</span>{previewEvent?.seed != null && <span>SEED {previewEvent.seed}</span>}</div>{current?.note && <div className="result-note">{current.note}</div>}</section></div>
        <section className="history"><div className="history-title"><div><span className="tiny-label">RASTREAMENTO</span><h3>Resultados por etapa</h3></div><span className="history-count">{events.filter(Boolean).length} / {allStages.length}</span></div><div className="history-list">{allStages.map((s, i) => <div key={s.id} className={`history-row ${events[i] ? 'has-result' : ''}`}><span className="history-index">{s.short}</span><div className="history-info"><b>{s.label}</b><span>{events[i]?.path ? events[i].path : 'Aguardando execução'}</span></div>{events[i]?.path ? <a className="open-file" href={`/asset?path=${encodeURIComponent(events[i].path)}`} target="_blank" rel="noreferrer">ABRIR PNG ↗</a> : <span className="history-pending">—</span>}</div>)}</div></section>
        <footer className="workspace-footer"><span>PIPELINE DE PIXEL ART <i>·</i> {active.tool}</span><span>AS SAÍDAS SÃO PRESERVADAS PARA COMPARAÇÃO</span></footer>
      </section>
    </main>
  </div>
}

createRoot(document.getElementById('root')).render(<App />)
