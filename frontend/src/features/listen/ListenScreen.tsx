import type { ChangeEvent } from 'react';

export type Caption = {
    id: string;
    originalText: string;
    translatedText?: string | null;
    translationStatus?: string;
    createdAt?: string;
    segments?: { start: number; end: number }[];
};
type Concept = { id: string; label: string; visualizationId?: string };
type Props = {
    inputSource: 'microphone' | 'tab' | 'recording' | 'text';
    onSourceChange: (source: Props['inputSource']) => void;
    status: string;
    sourceLanguage: string;
    targetLanguage: string;
    languages: { sources: string[]; targets: string[] };
    onSourceLanguageChange: (language: string) => void;
    onTargetLanguageChange: (language: string) => void;
    onStart: (source: 'microphone' | 'tab') => void;
    onPauseResume: () => void;
    onStop: () => void;
    captions: Caption[];
    partial: string;
    captionMode: string;
    captionSize: number;
    concept: Concept | null;
    onOpenVisualization: (id: string) => void;
    manual: string;
    onManualChange: (text: string) => void;
    onProcessText: () => void;
    onUpload: (file: File) => void;
    busy: boolean;
};
const languageNames: Record<string, string> = { auto: 'Auto detect', en: 'English', tl: 'Filipino' };
function ListenScreen(props: Props){
    const live = props.inputSource === 'microphone' || props.inputSource === 'tab';
    const active = props.status === 'Listening' || props.status === 'Paused' || props.status === 'Connecting';
    function selectFile(event: ChangeEvent<HTMLInputElement>){
        const file = event.target.files?.[0];
        if(file) props.onUpload(file);
    }
    return <section className="listenScreen">
        <div className="screenHeading"><h1>Listen</h1><span className="status" role="status">{props.status}</span></div>
        <div className="listenToolbar">
            <label>Input source<select value={props.inputSource} disabled={active} onChange={event => props.onSourceChange(event.target.value as Props['inputSource'])}><option value="microphone">Microphone</option><option value="tab">Browser tab audio</option><option value="recording">Recorded audio or video</option><option value="text">Manual text</option></select></label>
            <label>Teacher language<select value={props.sourceLanguage} disabled={active} onChange={event => props.onSourceLanguageChange(event.target.value)}>{props.languages.sources.map(code => <option key={code} value={code}>{languageNames[code] || code}</option>)}</select></label>
            <label>Caption language<select value={props.targetLanguage} disabled={active} onChange={event => props.onTargetLanguageChange(event.target.value)}>{props.languages.targets.map(code => <option key={code} value={code}>{languageNames[code] || code}</option>)}</select></label>
        </div>
        {live && <div className="recordBar">
            <strong>{props.inputSource === 'tab' ? 'Tab audio' : 'Microphone'}</strong>
            <div className="actions"><button className="primary" disabled={active} onClick={() => props.onStart(props.inputSource as 'microphone' | 'tab')}>Start listening</button><button disabled={props.status !== 'Listening' && props.status !== 'Paused'} onClick={props.onPauseResume}>{props.status === 'Paused' ? 'Resume' : 'Pause'}</button><button disabled={props.status !== 'Listening' && props.status !== 'Paused'} onClick={props.onStop}>Stop</button></div>
            {props.inputSource === 'tab' && <p>Choose a browser tab and enable its audio in the sharing dialog. Screen video is not sent to AralAccess.</p>}
        </div>}
        {props.inputSource === 'recording' && <div className="recordBar"><label>Choose a recording<input type="file" accept="audio/*,video/*" disabled={props.busy} onChange={selectFile}/></label><p>Uploaded recordings are processed after selection. They are not live captions.</p></div>}
        {props.inputSource === 'text' && <div className="recordBar"><label>Lecture text<textarea value={props.manual} onChange={event => props.onManualChange(event.target.value)} /></label><button disabled={!props.manual.trim() || props.busy} onClick={props.onProcessText}>Process text</button><p>Manual text is an alternative input, not live speech.</p></div>}
        <div className="listenGrid">
            <div className="captionPanel"><div className="panelHeading"><h2>Live captions</h2><small>{props.captions.length} segments</small></div><div className="captionFeed" aria-live="polite">{props.captions.length === 0 && !props.partial && <p className="empty">Captions will appear here when speech is recognized.</p>}{props.captions.map(item => <article className="captionSegment" key={item.id} style={{ fontSize: `${props.captionSize}em` }}><time>{item.segments?.[0] ? `${item.segments[0].start.toFixed(1)} s` : item.createdAt ? new Date(item.createdAt).toLocaleTimeString() : 'Text'}</time>{props.captionMode !== 'translated' && <p className="original">{item.originalText}</p>}{props.captionMode !== 'original' && <p className="translation">{item.translatedText || (item.translationStatus === 'pending' ? 'Translating…' : item.translationStatus === 'failed' ? 'Translation failed. Original caption remains available.' : 'No translation for this segment.')}</p>}</article>)}{props.partial && <p className="partial">{props.partial}</p>}</div></div>
            <aside className="conceptPanel"><h2>Current concept</h2>{props.concept ? <><strong>{props.concept.label}</strong><p>Explore the related simulation and build a question.</p>{props.concept.visualizationId && <button className="primary" onClick={() => props.onOpenVisualization(props.concept!.visualizationId!)}>Open visualization</button>}</> : <p className="empty">A relevant visualization will appear when a concept is detected.</p>}</aside>
        </div>
    </section>;
}
export default ListenScreen;
