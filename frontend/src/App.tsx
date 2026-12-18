import { useEffect, useRef, useState } from 'react';
import Visualizer, { type Visualization } from './features/visualize/Visualizer';
import ListenScreen, { type Caption } from './features/listen/ListenScreen';
import SpeakScreen from './features/speak/SpeakScreen';
import AskScreen, { type AskMessage } from './features/ask/AskScreen';
import LessonsScreen, { type LessonDetail, type Session } from './features/lessons/LessonsScreen';
import { openAudioCapture, type CaptureHandle, type LiveSource } from './services/audioCapture';
import { extractSceneMentions, validateSceneMention } from './features/visualize/sceneConfig';
import { useSceneStore } from './features/visualize/sceneStore';

const API = import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000';
async function api<T>(path: string, options?: RequestInit): Promise<T>{
    const response = await fetch(API + path, { ...options, headers: { ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }), ...options?.headers } });
    if(!response.ok){
        const body = await response.json().catch(() => ({}));
        throw new Error(body.error?.message || `HTTP ${response.status}`);
    }
    return response.json();
}
function App(){
    const [page, setPage] = useState('Listen');
    const [error, setError] = useState('');
    const [languages, setLanguages] = useState<{ sources: string[]; targets: string[] }>({ sources: [], targets: [] });
    const [sourceLanguage, setSourceLanguage] = useState('auto');
    const [targetLanguage, setTargetLanguage] = useState('tl');
    const [language, setLanguage] = useState('en');
    const [catalog, setCatalog] = useState<Visualization[]>([]);
    const [vizId, setVizId] = useState('ohms-law');
    const [captions, setCaptions] = useState<Caption[]>([]);
    const [partial, setPartial] = useState('');
    const [concept, setConcept] = useState<{ id: string; label: string; visualizationId?: string } | null>(null);
    const [inlineVizId, setInlineVizId] = useState('');
    const [vizPinned, setVizPinned] = useState(false);
    const [vizExpanded, setVizExpanded] = useState(false);
    const [lectureId, setLectureId] = useState('');
    const [status, setStatus] = useState('Idle');
    const [inputSource, setInputSource] = useState<'microphone' | 'tab' | 'recording' | 'text'>('microphone');
    const [manual, setManual] = useState('');
    const [vocab, setVocab] = useState<{ id: string; label: string; category: string }[]>([]);
    const [askText, setAskText] = useState('');
    const [conversation, setConversation] = useState<AskMessage[]>([]);
    const [askError, setAskError] = useState('');
    const [sessions, setSessions] = useState<Session[]>([]);
    const [lesson, setLesson] = useState<LessonDetail | null>(null);
    const [settings, setSettings] = useState(false);
    const [dark, setDark] = useState(false);
    const [fontSize, setFontSize] = useState(1);
    const [captionSize, setCaptionSize] = useState(1.2);
    const [captionMode, setCaptionMode] = useState('bilingual');
    const [rate, setRate] = useState(1);
    const [voice, setVoice] = useState('');
    const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
    const [busy, setBusy] = useState(false);
    const socketRef = useRef<WebSocket | null>(null);
    const captureRef = useRef<CaptureHandle | null>(null);
    const startedRef = useRef(false);
    const abortRef = useRef<AbortController | null>(null);
    const catalogRef = useRef(catalog);
    const vizPinnedRef = useRef(vizPinned);
    const applyMention = useSceneStore(state => state.applyMention);
    useEffect(() => { catalogRef.current = catalog; }, [catalog]);
    useEffect(() => { vizPinnedRef.current = vizPinned; }, [vizPinned]);
    useEffect(() => {
        Promise.all([api<{ sources: string[]; targets: string[] }>('/languages'), api<{ visualizations: Visualization[] }>('/api/visualizations')]).then(([langs, data]) => {
            setLanguages(langs); setCatalog(data.visualizations);
            if(!langs.targets.includes('tl')) setTargetLanguage(langs.targets[0] || 'en');
        }).catch(err => setError('Backend unavailable: ' + err.message));
        const update = () => setVoices(speechSynthesis.getVoices());
        if('speechSynthesis' in window){ update(); speechSynthesis.addEventListener('voiceschanged', update); }
        return () => { if('speechSynthesis' in window) speechSynthesis.removeEventListener('voiceschanged', update); };
    }, []);
    useEffect(() => {
        if(page === 'Speak') api<{ records: typeof vocab }>(`/api/aac/vocabulary?language=${language === 'tl' ? 'tl' : 'en'}${concept ? `&conceptId=${concept.id}` : ''}`).then(data => setVocab(data.records)).catch(err => setError(err.message));
        if(page === 'Lessons') api<{ sessions: Session[] }>('/api/sessions').then(data => setSessions(data.sessions)).catch(err => setError(err.message));
    }, [page, concept, language]);
    useEffect(() => () => {
        void captureRef.current?.stop();
        socketRef.current?.close();
        abortRef.current?.abort();
    }, []);
    function say(text: string){
        if(!('speechSynthesis' in window)){ setError('Speech output is unavailable in this browser. Use the large text display.'); return; }
        const utterance = new SpeechSynthesisUtterance(text);
        const selected = voices.find(item => item.name === voice);
        const filipinoVoice = voices.find(item => /^(fil|tl)/i.test(item.lang));
        if(language === 'tl' && !filipinoVoice && !selected){
            setError('A Filipino speech voice is unavailable. Use Approve & display, or select another voice in Settings.');
            return;
        }
        utterance.voice = selected || (language === 'tl' ? filipinoVoice || null : null);
        utterance.lang = utterance.voice?.lang || (language === 'tl' ? 'fil-PH' : 'en-US');
        utterance.rate = rate;
        speechSynthesis.cancel(); speechSynthesis.speak(utterance);
    }
    function cleanup(){
        const capture = captureRef.current;
        captureRef.current = null;
        startedRef.current = false;
        if(capture) void capture.stop();
    }
    function applyLectureText(text: string, segmentId: string){
        for(const mention of extractSceneMentions(text, segmentId)){
            const definition = catalogRef.current.find(item => item.id === mention.visualizationId);
            if(!definition) continue;
            const validated = validateSceneMention(mention, definition.params);
            if(Object.keys(validated.params).length) applyMention(validated);
        }
    }
    async function start(source: LiveSource){
        setError('');
        setStatus('Connecting');
        try{
            if(socketRef.current && socketRef.current.readyState !== WebSocket.CLOSED) socketRef.current.close();
            const capture = await openAudioCapture(source, pcm => {
                if(startedRef.current && socketRef.current?.readyState === WebSocket.OPEN) socketRef.current.send(pcm);
            }, () => {
                if(socketRef.current?.readyState === WebSocket.OPEN) socketRef.current.send(JSON.stringify({ type: 'stop' }));
                cleanup();
                setStatus('Stopped');
                setError('Audio sharing ended. Start a new session to continue.');
            });
            captureRef.current = capture;
            const ready = await fetch(API + '/ready');
            if(!ready.ok) throw new Error('Speech and translation are still starting. Try again when the backend is ready.');
            const socket = new WebSocket(API.replace(/^http/, 'ws') + '/ws/transcribe'); socketRef.current = socket;
            socket.onmessage = event => {
                if(socketRef.current !== socket) return;
                const data = JSON.parse(event.data);
                if(data.type === 'ready') socket.send(JSON.stringify({ type: 'start', sourceLanguage, targetLanguage, sampleRateHz: capture.sampleRate, lectureId: lectureId || null }));
                if(data.type === 'started'){ startedRef.current = true; setLectureId(data.lectureId); setStatus('Listening'); }
                if(data.type === 'paused') setStatus('Paused');
                if(data.type === 'resumed') setStatus('Listening');
                if(data.type === 'stopped') setStatus('Stopped');
                if(data.type === 'transcript.partial') setPartial(data.text);
                if(data.type === 'transcript.final'){
                    setPartial('');
                    setCaptions(items => [...items, data].slice(-200));
                    applyLectureText(data.refinedText || data.originalText, data.id);
                }
                if(data.type === 'translation.final') setCaptions(items => items.map(item => item.id === data.transcriptId ? { ...item, translatedText: data.translatedText, translationStatus: 'complete' } : item));
                if(data.type === 'translation.failed') setCaptions(items => items.map(item => item.id === data.transcriptId ? { ...item, translationStatus: 'failed' } : item));
                if(data.type === 'concept.detected' && data.active){
                    setConcept(data.concept);
                    if(data.concept.visualizationId && data.concept.confidence >= 0.65) setInlineVizId(current => {
                        const scene = useSceneStore.getState().scenes[current];
                        return vizPinnedRef.current || scene?.elementId || scene?.question ? current : data.concept.visualizationId;
                    });
                }
                if(data.type === 'error') setError(data.message);
            };
            socket.onerror = () => { if(socketRef.current === socket) setError('Live connection failed. Check backend readiness.'); };
            socket.onclose = () => {
                if(socketRef.current !== socket) return;
                cleanup();
                setStatus(value => value === 'Stopped' ? value : 'Disconnected');
            };
        }catch(err){ cleanup(); setStatus('Idle'); setError(String(err instanceof Error ? err.message : err)); }
    }
    function pauseResume(){
        const paused = status !== 'Paused';
        captureRef.current?.pause(paused);
        socketRef.current?.send(JSON.stringify({ type: paused ? 'pause' : 'resume' }));
        setStatus(paused ? 'Paused' : 'Listening');
    }
    function stop(){
        if(socketRef.current?.readyState === WebSocket.OPEN) socketRef.current.send(JSON.stringify({ type: 'stop' }));
        cleanup();
        setStatus('Stopped');
    }
    async function processText(){
        if(!manual.trim()) return;
        try{
            const data = await api<{ originalText: string; translatedText?: string; translationStatus: string; concepts: { id: string; label: string; visualizationId?: string }[] }>('/api/transcribe/text', { method: 'POST', body: JSON.stringify({ text: manual, sourceLanguage, targetLanguage }) });
            setCaptions(items => [...items, { ...data, id: crypto.randomUUID() }]); if(data.concepts[0]) setConcept(data.concepts[0]); setManual('');
        }catch(err){ setError(String(err)); }
    }
    async function upload(file: File){
        const body = new FormData(); body.append('file', file); setBusy(true);
        try{
            const data = await api<{ originalText: string; translatedText?: string; translationStatus: string; concepts: { id: string; label: string; visualizationId?: string }[] }>('/api/transcribe/file', { method: 'POST', body });
            setCaptions(items => [...items, { ...data, id: crypto.randomUUID() }]); if(data.concepts[0]) setConcept(data.concepts[0]);
        }catch(err){ setError(String(err)); }finally{ setBusy(false); }
    }
    async function ask(){
        const prompt = askText.trim();
        if(!prompt || busy) return;
        const next = [...conversation, { role: 'user', content: prompt }];
        setConversation([...next, { role: 'assistant', content: '' }]); setAskText(''); setBusy(true); setAskError('');
        const controller = new AbortController(); abortRef.current = controller;
        try{
            const response = await fetch(API + '/api/assistant/stream', { method: 'POST', signal: controller.signal, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ messages: next, language, lectureId: lectureId || null, includeContext: true }) });
            if(!response.ok){
                const body = await response.json().catch(() => ({}));
                throw new Error(body.error?.message || `Assistant returned ${response.status}.`);
            }
            if(!response.body) throw new Error('Streaming response is unavailable.');
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';
            let finished = false;
            while(true){
                const { value, done } = await reader.read();
                if(done) break;
                buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');
                const blocks = buffer.split('\n\n');
                buffer = blocks.pop() || '';
                for(const block of blocks){
                    const eventName = block.match(/^event:\s*(.+)$/m)?.[1];
                    const dataLine = block.match(/^data:\s*(.+)$/m)?.[1];
                    if(!dataLine) continue;
                    const data = JSON.parse(dataLine);
                    if(eventName === 'delta') setConversation(items => items.map((item, index) => index === items.length - 1 ? { ...item, content: item.content + data.text } : item));
                    if(eventName === 'done'){
                        finished = true;
                        setConversation(items => items.map((item, index) => index === items.length - 1 ? { ...item, references: data.references } : item));
                    }
                    if(eventName === 'error') throw new Error(data.message || 'Assistant response failed.');
                }
            }
            if(!finished) throw new Error('Assistant stream ended before completion.');
        }catch(err){
            setConversation(next);
            setAskText(prompt);
            if(!controller.signal.aborted) setAskError(String(err instanceof Error ? err.message : err));
        }finally{ setBusy(false); }
    }
    return <div className={dark ? 'app dark' : 'app'} style={{ fontSize: `${fontSize}rem` }}>
        <header className="appHeader"><strong>AralAccess</strong><nav aria-label="Primary navigation">{['Listen', 'Speak', 'Visualize', 'Ask', 'Lessons'].map(item => <button key={item} aria-current={page === item ? 'page' : undefined} className={page === item ? 'active' : ''} onClick={() => setPage(item)}>{item}</button>)}</nav><button className="settingsButton" aria-expanded={settings} onClick={() => setSettings(!settings)}>Settings</button></header>
        <main className={page === 'Listen' ? 'listenMain' : ''}>
            {error && <div className="error" role="alert">{error} <button onClick={() => setError('')}>Dismiss</button></div>}
            {settings && <section className="panel"><h2>Accessibility settings</h2><div className="controls"><label>Theme<select value={dark ? 'dark' : 'light'} onChange={event => setDark(event.target.value === 'dark')}><option>light</option><option>dark</option></select></label><label>Text size<input type="range" min="0.9" max="1.5" step="0.1" value={fontSize} onChange={event => setFontSize(+event.target.value)} /></label><label>Caption size<input type="range" min="1" max="2" step="0.1" value={captionSize} onChange={event => setCaptionSize(+event.target.value)} /></label><label>Caption mode<select value={captionMode} onChange={event => setCaptionMode(event.target.value)}><option value="bilingual">Bilingual</option><option value="original">Original</option><option value="translated">Translated</option></select></label><label>Speech rate<input type="range" min="0.6" max="1.5" step="0.1" value={rate} onChange={event => setRate(+event.target.value)} /></label><label>Voice<select value={voice} onChange={event => setVoice(event.target.value)}><option value="">Browser default</option>{voices.map(item => <option key={item.name}>{item.name}</option>)}</select></label></div><p>Available Filipino voices: {voices.filter(item => /^(fil|tl)/i.test(item.lang)).length}. Filipino text remains available without a matching voice.</p></section>}
            {page === 'Listen' && <ListenScreen
                inputSource={inputSource}
                onSourceChange={setInputSource}
                status={status}
                sourceLanguage={sourceLanguage}
                targetLanguage={targetLanguage}
                languages={languages}
                onSourceLanguageChange={setSourceLanguage}
                onTargetLanguageChange={setTargetLanguage}
                onStart={start}
                onPauseResume={pauseResume}
                onStop={stop}
                captions={captions}
                partial={partial}
                captionMode={captionMode}
                captionSize={captionSize}
                concept={concept}
                inlineVizId={inlineVizId}
                vizPinned={vizPinned}
                vizExpanded={vizExpanded}
                onPinVisualization={() => setVizPinned(value => { vizPinnedRef.current = !value; return !value; })}
                onExpandVisualization={() => setVizExpanded(value => !value)}
                onOpenVisualization={id => { setVizId(id); setPage('Visualize'); }}
                onAcceptVisualization={id => { setInlineVizId(id); vizPinnedRef.current = false; setVizPinned(false); }}
                visualization={<Visualizer mode="inline" catalog={catalog} vizId={inlineVizId} onVizChange={setInlineVizId} lectureId={lectureId} language={language} onLanguageChange={setLanguage} onError={setError} onSpeak={say} onAsk={text => { setAskText(text); setPage('Ask'); }} />}
                manual={manual}
                onManualChange={setManual}
                onProcessText={processText}
                onUpload={upload}
                busy={busy}
            />}
            {page === 'Visualize' && <Visualizer
                key={vizId}
                catalog={catalog}
                vizId={vizId}
                onVizChange={setVizId}
                lectureId={lectureId}
                language={language}
                onLanguageChange={setLanguage}
                onError={setError}
                onSpeak={say}
                onAsk={text => { setAskText(text); setPage('Ask'); }}
            />}
            {page === 'Speak' && <SpeakScreen vocabulary={vocab} conceptLabel={concept?.label} language={language === 'tl' ? 'tl' : 'en'} onLanguageChange={setLanguage} speechLanguage={voices.find(item => item.name === voice)?.lang || (language === 'tl' ? voices.find(item => /^(fil|tl)/i.test(item.lang))?.lang || 'Unavailable' : 'Browser default')} onSpeak={say} />}
            {page === 'Ask' && <AskScreen
                messages={conversation}
                draft={askText}
                onDraftChange={setAskText}
                onSend={ask}
                onCancel={() => abortRef.current?.abort()}
                busy={busy}
                error={askError}
                concept={concept}
                onOpenVisualization={id => { setVizId(id); setPage('Visualize'); }}
            />}
            {page === 'Lessons' && <LessonsScreen
                sessions={sessions}
                lesson={lesson}
                apiBase={API}
                onOpen={id => api<LessonDetail>(`/api/sessions/${id}`).then(setLesson).catch(err => setError(err.message))}
                onDelete={id => api(`/api/sessions/${id}`, { method: 'DELETE' }).then(() => {
                    setSessions(items => items.filter(item => item.id !== id));
                    setLesson(null);
                }).catch(err => setError(err.message))}
            />}
        </main>
    </div>;
}
export default App;
