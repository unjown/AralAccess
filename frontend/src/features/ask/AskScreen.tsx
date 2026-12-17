export type AskMessage = { role: string; content: string; references?: { segmentId: string; start: number; text: string }[] };
type Props = {
    messages: AskMessage[];
    draft: string;
    onDraftChange: (text: string) => void;
    onSend: () => void;
    onCancel: () => void;
    busy: boolean;
    error: string;
    concept?: { label: string; visualizationId?: string } | null;
    onOpenVisualization: (id: string) => void;
};
function AskScreen({ messages, draft, onDraftChange, onSend, onCancel, busy, error, concept, onOpenVisualization }: Props){
    return <section className="askScreen"><div className="screenHeading"><h1>Ask</h1><span className="status">{busy ? 'Responding' : 'Ready'}</span></div>
        {concept && <div className="askSuggestions"><span>From this lesson</span><button onClick={() => onDraftChange(`Explain ${concept.label.toLowerCase()} simply.`)}>Explain {concept.label}</button><button onClick={() => onDraftChange(`Can you give an example of ${concept.label.toLowerCase()}?`)}>Give an example</button>{concept.visualizationId && <button onClick={() => onOpenVisualization(concept.visualizationId!)}>Open visualization</button>}</div>}
        <div className="conversation" aria-live="polite">{messages.length === 0 && <p className="empty">Ask a question about the current lesson.</p>}{messages.map((item, index) => <article className={item.role === 'user' ? 'chatMessage userMessage' : 'chatMessage'} key={index}><strong>{item.role === 'user' ? 'You' : 'AralAccess'}</strong><p>{item.content || '…'}</p>{item.references && item.references.length > 0 && <details><summary>Transcript references</summary>{item.references.map(ref => <p key={ref.segmentId}><time>{ref.start.toFixed(1)} s</time> {ref.text}</p>)}</details>}</article>)}</div>
        {error && <div className="error" role="alert">{error} <button onClick={onSend} disabled={busy || !draft.trim()}>Retry</button></div>}
        <div className="chatComposer"><label className="srOnly" htmlFor="askDraft">Question</label><textarea id="askDraft" rows={2} placeholder="Ask about this lesson" value={draft} onChange={event => onDraftChange(event.target.value)} onKeyDown={event => { if(event.key === 'Enter' && !event.shiftKey){ event.preventDefault(); onSend(); } }} /><button className="primary" disabled={busy || !draft.trim()} onClick={onSend}>Send</button><button disabled={!busy} onClick={onCancel}>Cancel</button></div>
    </section>;
}
export default AskScreen;
