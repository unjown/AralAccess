import { lazy, Suspense, useCallback, useEffect, useMemo, useState, type KeyboardEvent } from 'react';
import { bubbleSortSteps, functionValue, newtonAcceleration, ohmsCurrent, projectile } from './calculations';
import { initialScene, useSceneStore } from './sceneStore';

type Param = { name: string; type: string; min: number | null; max: number | null; step: number | null; default: number | string; unit: string | null; options?: string[]; labelEn: string; labelTl: string };
type Element = { id: string; labelEn: string; labelTl: string };
export type Visualization = { id: string; title: string; titleTl: string; params: Param[]; elements: Element[] };
type Props = {
    mode?: 'inline' | 'full';
    catalog: Visualization[];
    vizId: string;
    onVizChange: (id: string) => void;
    lectureId: string;
    language: string;
    onLanguageChange: (language: string) => void;
    onError: (message: string) => void;
    onSpeak: (text: string) => void;
    onAsk: (text: string) => void;
};
const API = import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000';
const intents = ['why', 'how', 'what_if', 'explain', 'example', 'compare', 'repeat', 'dont_understand'];
const Newton3DScene = lazy(() => import('./Newton3DScene'));
async function post<T>(path: string, payload: object): Promise<T>{
    const response = await fetch(API + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await response.json();
    if(!response.ok) throw new Error(data.error?.message || `HTTP ${response.status}`);
    return data;
}
function Visualizer({ mode = 'full', catalog, vizId, onVizChange, lectureId, language, onLanguageChange, onError, onSpeak, onAsk }: Props){
    const viz = catalog.find(item => item.id === vizId);
    const scene = useSceneStore(state => state.scenes[vizId]) || initialScene();
    const setScene = useSceneStore(state => state.setScene);
    const setParameter = useSceneStore(state => state.setParameter);
    const setSortInput = useSceneStore(state => state.setSortInput);
    const resetScene = useSceneStore(state => state.resetScene);
    const params = scene.params;
    const [invalid, setInvalid] = useState('');
    const elementId = scene.elementId;
    const [intent, setIntent] = useState('why');
    const [suggestions, setSuggestions] = useState<{ text: string; source: string }[]>([]);
    const question = scene.question;
    const [approved, setApproved] = useState('');
    const [busy, setBusy] = useState(false);
    const [viewMode, setViewMode] = useState<'svg' | 'three'>('three');
    const [threeUnavailable, setThreeUnavailable] = useState(false);
    const handleThreeUnavailable = useCallback(() => setThreeUnavailable(true), []);
    const { sortInput, sortIndex, playing } = scene;
    const element = viz?.elements.find(item => item.id === elementId);
    const effectiveParams = { ...Object.fromEntries(viz?.params.map(item => [item.name, item.default]) || []), ...params };
    const numeric = (name: string, fallback: number) => Number(effectiveParams[name] ?? fallback);
    const steps = useMemo(() => {
        try{
            const fields = sortInput.split(',');
            if(fields.length < 4 || fields.length > 12 || fields.some(item => !item.trim())) return [];
            return bubbleSortSteps(fields.map(item => Number(item.trim())));
        }catch{ return []; }
    }, [sortInput]);
    const currentStep = steps[Math.min(sortIndex, steps.length - 1)];
    useEffect(() => {
        if(!playing || sortIndex >= steps.length - 1){ return; }
        const timer = window.setTimeout(() => setScene(vizId, { sortIndex: sortIndex + 1 }), 650);
        return () => window.clearTimeout(timer);
    }, [playing, sortIndex, steps.length, setScene, vizId]);
    const motion = vizId === 'projectile-motion' ? projectile(numeric('velocity', 20), numeric('angle', 45), numeric('gravity', 9.8)) : null;
    const trajectory = motion ? Array.from({ length: 51 }, (_, index) => {
        const point = motion.positionAt(motion.flightTime * index / 50);
        return `${index ? 'L' : 'M'}${30 + point.x / Math.max(100, motion.range) * 540},${190 - point.y / Math.max(30, motion.maximumHeight) * 145}`;
    }).join(' ') : '';
    const kind = String(effectiveParams.functionType ?? 'quadratic');
    const functionPoints = ['linear', 'quadratic'].includes(kind) ? Array.from({ length: 101 }, (_, index) => {
        const x = -10 + index / 5;
        const y = functionValue(kind, numeric('a', 1), numeric('b', 1), numeric('c', 0), x);
        return `${index ? 'L' : 'M'}${300 + x * 25},${115 - Math.max(-100, Math.min(100, y))}`;
    }).join(' ') : '';
    const result = vizId === 'ohms-law' ? `I = V/R = ${ohmsCurrent(numeric('voltage', 5), numeric('resistance', 100)).toFixed(3)} A` :
        vizId === 'newtons-laws' ? `Net force = F − μmg = ${(numeric('force', 100) - numeric('friction', 0) * numeric('mass', 10) * 9.8).toFixed(2)} N · a = Fnet/m = ${newtonAcceleration(numeric('force', 100) - numeric('friction', 0) * numeric('mass', 10) * 9.8, numeric('mass', 10)).toFixed(2)} m/s²` :
        motion ? `Range ${motion.range.toFixed(2)} m · Height ${motion.maximumHeight.toFixed(2)} m · Time ${motion.flightTime.toFixed(2)} s` :
        vizId === 'math-functions' ? kind === 'linear' ? `y = ${effectiveParams.a ?? 1}x + ${effectiveParams.b ?? 1}` : `y = ${effectiveParams.a ?? 1}x² + ${effectiveParams.b ?? 1}x + ${effectiveParams.c ?? 0}` : '';
    function updateParam(spec: Param, raw: string){
        if(spec.type === 'enum'){
            if(spec.options?.includes(raw)) setParameter(vizId, spec.name, raw);
            return;
        }
        if(raw.trim() === '' || !Number.isFinite(Number(raw)) || (spec.min !== null && Number(raw) < spec.min) || (spec.max !== null && Number(raw) > spec.max) || (spec.type === 'integer' && !Number.isInteger(Number(raw)))){
            setInvalid(`${spec.labelEn} must be between ${spec.min} and ${spec.max}.`);
            return;
        }
        setInvalid('');
        setParameter(vizId, spec.name, Number(raw));
        if(spec.name === 'arraySize'){
            const size = Number(raw);
            setScene(vizId, { sortInput: Array.from({ length: size }, (_, index) => ((size * 7 + index * 11) % 19) + 1).join(', '), sortIndex: 0, playing: false });
        }
    }
    async function selectElement(id: string){
        setScene(vizId, { elementId: id, question: '' }); setSuggestions([]);
        const currentParams = vizId === 'sorting-algorithms' ? { ...effectiveParams, arraySize: steps[0]?.values.length || 8 } : effectiveParams;
        try{ await post('/api/visualizations/config', { visualizationId: vizId, params: currentParams, elementId: id, language }); }
        catch(err){ onError(String(err)); }
    }
    function selectProps(id: string){
        return {
            role: 'button' as const,
            tabIndex: 0,
            'aria-label': `Select ${viz?.elements.find(item => item.id === id)?.labelEn || id}`,
            className: elementId === id ? 'diagramSelected' : '',
            onClick: () => { void selectElement(id); },
            onKeyDown: (event: KeyboardEvent<SVGElement>) => {
                if(event.key === 'Enter' || event.key === ' '){ event.preventDefault(); void selectElement(id); }
            },
        };
    }
    async function suggest(){
        if(!element) return;
        setBusy(true);
        try{
            const currentParams = vizId === 'sorting-algorithms' ? { ...effectiveParams, arraySize: steps[0]?.values.length || 8 } : effectiveParams;
            const data = await post<{ suggestions: typeof suggestions; questionText: string }>('/api/questions', { visualizationId: vizId, elementId, params: currentParams, intent, targetLanguage: language, lectureId: lectureId || null });
            setSuggestions(data.suggestions.slice(0, 3)); setScene(vizId, { question: data.questionText });
        }catch(err){ onError(String(err)); }finally{ setBusy(false); }
    }
    async function approve(action: 'display' | 'speak' | 'ask'){
        const text = question.trim();
        if(!text) return;
        if(lectureId){
            try{ await post(`/api/sessions/${lectureId}/questions`, { text, language, source: suggestions[0]?.source || 'manual', visualizationId: vizId, elementId, intent, approved: true }); }
            catch(err){ onError('Question could not be saved: ' + String(err)); }
        }
        setApproved(text);
        if(action === 'speak') onSpeak(text);
        if(action === 'ask') onAsk(text);
    }
    return <section className={mode === 'inline' ? 'visualizeScreen inlineVisualize' : 'visualizeScreen'}>
        {mode === 'full' && <><div className="screenHeading"><h1>Visualize</h1><span className="status">Interactive simulation</span></div>
        <label>Visualization<select value={vizId} onChange={event => onVizChange(event.target.value)}>{catalog.map(item => <option value={item.id} key={item.id}>{item.title}</option>)}</select></label></>}
        {viz && <div className="vizWorkspace"><div className="simulationPane">
            {vizId === 'newtons-laws' && <div className="actions"><button aria-pressed={viewMode === 'three' && !threeUnavailable} disabled={threeUnavailable} onClick={() => setViewMode('three')}>3D model</button><button aria-pressed={viewMode === 'svg' || threeUnavailable} onClick={() => setViewMode('svg')}>2D diagram</button>{threeUnavailable && <small>WebGL unavailable; 2D diagram is active.</small>}</div>}
            {vizId === 'newtons-laws' && viewMode === 'three' && !threeUnavailable ? <Suspense fallback={<p>Loading 3D model…</p>}><Newton3DScene mass={numeric('mass', 10)} force={numeric('force', 100)} acceleration={newtonAcceleration(numeric('force', 100) - numeric('friction', 0) * numeric('mass', 10) * 9.8, numeric('mass', 10))} selectedElement={elementId} onSelect={selectElement} onUnavailable={handleThreeUnavailable} /></Suspense> : <div className="diagram"><svg viewBox="0 0 600 230" role="group" aria-label={viz.title + ' diagram'}>
                {vizId === 'ohms-law' && <><path d="M100 50 H330 M430 50 H470 V180 H100 V138 M100 92 V50" fill="none" stroke="currentColor" strokeWidth="3"/><path {...selectProps('resistor')} d="M330 50 l10 -15 20 30 20 -30 20 30 20 -30 10 15" fill="none" stroke="currentColor" strokeWidth="8"/><circle {...selectProps('battery')} cx="100" cy="115" r="23" fill="#e7efe5" stroke="currentColor" strokeWidth="3"/><text x="91" y="122" fill="currentColor" fontSize="19">+</text><text {...selectProps('current')} x="190" y="125" fill="currentColor" fontSize="22">{voltageLabel(numeric('voltage', 5), numeric('resistance', 100))}</text></>}
                {vizId === 'projectile-motion' && <><path d="M30 190 H570" stroke="currentColor"/><path {...selectProps('trajectory')} d={trajectory} fill="none" stroke="currentColor" strokeWidth="8"/><circle {...selectProps('angle')} cx="30" cy="190" r="9" fill="#1f6f4c"/><circle {...selectProps('landingPoint')} cx="570" cy="190" r="9" fill="#1f6f4c"/></>}
                {vizId === 'newtons-laws' && <><rect {...selectProps('block')} x={240 + Math.max(-90, Math.min(90, (numeric('force', 100) - numeric('friction', 0) * numeric('mass', 10) * 9.8) / numeric('mass', 10) * 5))} y="100" width="110" height="85" fill="none" stroke="currentColor" strokeWidth="4"/><path {...selectProps('forceArrow')} d="M80 140 H225" stroke="currentColor" strokeWidth="8"/><text x="110" y="120" fill="currentColor">F = {numeric('force', 100)} N</text></>}
                {vizId === 'math-functions' && <><path d="M40 115 H560 M300 15 V215" stroke="currentColor"/><path {...selectProps('curve')} d={functionPoints} fill="none" stroke="currentColor" strokeWidth="7"/></>}
                {vizId === 'sorting-algorithms' && currentStep?.values.map((value, index) => {
                    const max = Math.max(...currentStep.values.map(Math.abs), 1);
                    return <g key={index}><rect {...selectProps('bars')} x={35 + index * 530 / currentStep.values.length} y={190 - Math.abs(value) / max * 145} width={450 / currentStep.values.length} height={Math.abs(value) / max * 145} fill={currentStep.comparison?.includes(index) ? '#c77b28' : '#1f6f4c'}/><text x={40 + index * 530 / currentStep.values.length} y="210" fill="currentColor">{value}</text></g>;
                })}
            </svg></div>}<p className="formula">{result}</p>
            {vizId === 'projectile-motion' && <p>Idealized motion: no air resistance; gravity is adjustable.</p>}
            {vizId === 'newtons-laws' && <p>Horizontal model with friction force μmg. At zero friction, a = F/m.</p>}
            <h2>Select a component</h2><div className="chips">{viz.elements.map(item => <button key={item.id} className={elementId === item.id ? 'selected' : ''} onClick={() => selectElement(item.id)}>{item.labelEn} / {item.labelTl}</button>)}</div>
            </div><aside className="vizSide"><h2>Adjust the simulation</h2>
<div className="controls">{viz.params.map(spec => <label key={spec.name}>{spec.labelEn} / {spec.labelTl} {spec.unit && `(${spec.unit})`}{spec.type === 'enum' ? <select value={effectiveParams[spec.name] ?? spec.default} onChange={event => updateParam(spec, event.target.value)}>{spec.options?.filter(item => vizId !== 'math-functions' || ['linear', 'quadratic'].includes(item)).filter(item => vizId !== 'sorting-algorithms' || item === 'bubble').map(item => <option key={item}>{item}</option>)}</select> : <input type="number" min={spec.min ?? undefined} max={spec.max ?? undefined} step={spec.step ?? undefined} value={effectiveParams[spec.name] ?? spec.default} onChange={event => updateParam(spec, event.target.value)} />}{<small className="paramSource">{scene.userOverrides.includes(spec.name) ? 'Adjusted by student' : scene.evidence[spec.name] ? `From lecture: ${scene.evidence[spec.name]}` : 'Default value'}</small>}</label>)}</div>
            {invalid && <p className="error" role="alert">{invalid}</p>}
            <button onClick={() => resetScene(vizId)}>Reset values</button>
            {vizId === 'sorting-algorithms' && <div><label>Array (comma separated, 4 to 12 numbers)<input value={sortInput} onChange={event => setSortInput(vizId, event.target.value)} /></label>{steps.length === 0 && <p className="error">Enter 4 to 12 finite numbers.</p>}<div className="actions"><button disabled={!steps.length} onClick={() => setScene(vizId, { sortIndex: 0, playing: false })}>Reset</button><button disabled={sortIndex === 0} onClick={() => setScene(vizId, { sortIndex: sortIndex - 1 })}>Previous</button><button disabled={sortIndex >= steps.length - 1} onClick={() => setScene(vizId, { sortIndex: sortIndex + 1 })}>Next</button><button disabled={!steps.length || sortIndex >= steps.length - 1} onClick={() => setScene(vizId, { playing: !playing })}>{playing ? 'Pause' : 'Play'}</button></div><p>Step {sortIndex} of {Math.max(0, steps.length - 1)}. {currentStep?.comparison ? `Comparing positions ${currentStep.comparison[0] + 1} and ${currentStep.comparison[1] + 1}. ${currentStep.swapped ? 'Swapped.' : 'No swap.'}` : 'Initial array.'} Values: {currentStep?.values.join(', ')}</p></div>}
            {element && <div className="questionBuilder"><h2>Question about {element.labelEn}</h2><div className="controls"><label>Intent<select value={intent} onChange={event => setIntent(event.target.value)}>{intents.map(item => <option key={item} value={item}>{item.replaceAll('_', ' ')}</option>)}</select></label><label>Language<select value={language} onChange={event => onLanguageChange(event.target.value)}><option value="en">English</option><option value="tl">Filipino</option><option value="taglish">Taglish</option></select></label></div><button disabled={busy} onClick={suggest}>Suggest questions</button>{suggestions.map((item, index) => <button className="wide" key={index} onClick={() => setScene(vizId, { question: item.text })}>{item.text} ({item.source})</button>)}<label>Edit before approving<textarea value={question} onChange={event => setScene(vizId, { question: event.target.value })} /></label><div className="actions"><button disabled={!question.trim()} onClick={() => approve('display')}>Approve & display</button><button disabled={!question.trim()} onClick={() => approve('speak')}>Approve & speak</button><button disabled={!question.trim()} onClick={() => approve('ask')}>Ask assistant</button></div>{approved && <div className="large">{approved}</div>}</div>}
</aside></div>}
    </section>;
}
function voltageLabel(voltage: number, resistance: number): string{
    return `${voltage} V · ${resistance} Ω · ${ohmsCurrent(voltage, resistance).toFixed(3)} A`;
}
export default Visualizer;
