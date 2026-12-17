import { useState } from 'react';

type RecordItem = { id: string; label: string; category: string };
type Props = { vocabulary: RecordItem[]; conceptLabel?: string; language: string; onLanguageChange: (value: string) => void; speechLanguage: string; onSpeak: (text: string) => void };
const sections = [
    { id: 'basic', title: 'Quick responses' },
    { id: 'question_word', title: 'Questions' },
    { id: 'comprehension', title: 'Comprehension' },
    { id: 'lesson', title: 'Current lesson terminology' },
];
function SpeakScreen({ vocabulary, conceptLabel, language, onLanguageChange, speechLanguage, onSpeak }: Props){
    const [message, setMessage] = useState('');
    const [selected, setSelected] = useState<string[]>([]);
    const [recent, setRecent] = useState<string[]>([]);
    const [displayText, setDisplayText] = useState('');
    const seen = new Set<string>();
    const records = vocabulary.filter(item => {
        const normalized = item.label.toLocaleLowerCase().replace(/\s+/g, ' ').trim();
        if(seen.has(normalized)) return false;
        seen.add(normalized);
        return true;
    });
    function addWord(item: RecordItem){
        setMessage(value => value + (value.trim() ? ' ' : '') + item.label);
        setSelected(items => [...items, item.id]);
    }
    function approve(mode: 'speak' | 'display'){
        const text = message.trim();
        if(!text) return;
        setRecent(items => [text, ...items].slice(0, 6));
        if(mode === 'speak') onSpeak(text);
        if(mode === 'display') setDisplayText(text);
    }
    const terms = records.filter(item => !['basic', 'question_word', 'comprehension'].includes(item.category));
    return <section className="speakScreen">
        <div className="screenHeading"><h1>Speak</h1>{conceptLabel && <span className="status">{conceptLabel}</span>}</div>
        <div className="speakOptions"><label>Communication language<select value={language} onChange={event => onLanguageChange(event.target.value)}><option value="en">English</option><option value="tl">Filipino</option></select></label><span className="muted">Speech voice: {speechLanguage}</span></div>
        <div className="speakLayout"><div className="vocabularyGroups">{sections.map(section => {
            const items = section.id === 'lesson' ? terms : records.filter(item => item.category === section.id);
            return <div className="vocabularyGroup" key={section.id}><h2>{section.title}</h2><div className="chips">{items.length ? items.map(item => <button className={selected.includes(item.id) ? 'selected' : ''} aria-pressed={selected.includes(item.id)} key={item.id} onClick={() => addWord(item)}>{item.label}</button>) : <p className="empty">Lesson terms appear when a concept is detected.</p>}</div></div>;
        })}</div><aside className="composerPanel"><h2>Custom message</h2><label className="srOnly" htmlFor="aacMessage">Message to communicate</label><textarea id="aacMessage" value={message} onChange={event => { setMessage(event.target.value); setSelected([]); }} placeholder="Type a message or select words" /><div className="actions"><button className="primary" disabled={!message.trim()} onClick={() => approve('speak')}>Approve & speak</button><button disabled={!message.trim()} onClick={() => approve('display')}>Approve & display</button><button onClick={() => { setMessage(''); setSelected([]); }}>Clear</button></div>{conceptLabel && <div className="questionPrompts"><h3>Question starters</h3><button onClick={() => setMessage(`Could you explain ${conceptLabel.toLowerCase()}?`)}>Explain this concept</button><button onClick={() => setMessage(`Can you give an example of ${conceptLabel.toLowerCase()}?`)}>Give an example</button></div>}<h3>Recent messages</h3><div className="recentList">{recent.map((item, index) => <button key={index} onClick={() => setMessage(item)}>{item}</button>)}</div></aside></div>
        {displayText && <div className="displayOverlay" role="dialog" aria-modal="true" aria-label="Large text communication" onKeyDown={event => { if(event.key === 'Escape') setDisplayText(''); }}><button autoFocus className="closeDisplay" onClick={() => setDisplayText('')}>Close</button><p>{displayText}</p></div>}
    </section>;
}
export default SpeakScreen;
