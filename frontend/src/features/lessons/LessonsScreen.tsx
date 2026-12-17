import { useState } from 'react';

export type Session = { id: string; subject?: string; createdAt: string; segmentCount: number };
export type LessonDetail = {
    session: Session;
    segments: { id: string; text: string; refinedText?: string | null; translatedText?: string; start: number; end: number }[];
    concepts: { id: string; label: string }[];
    questions: { id: string; text: string }[];
    visualizations: { id: string; visualizationId: string }[];
};
type Props = {
    sessions: Session[];
    lesson: LessonDetail | null;
    onOpen: (id: string) => void;
    onDelete: (id: string) => void;
    apiBase: string;
};
function LessonsScreen({ sessions, lesson, onOpen, onDelete, apiBase }: Props){
    const [search, setSearch] = useState('');
    const filtered = sessions.filter(item => `${item.subject || ''} ${item.createdAt}`.toLocaleLowerCase().includes(search.toLocaleLowerCase()));
    const duration = lesson?.segments.length ? Math.max(...lesson.segments.map(item => item.end)) : 0;
    return <section className="lessonsScreen"><div className="screenHeading"><h1>Lessons</h1><span className="status">{sessions.length} saved</span></div><div className="lessonsLayout"><div className="lessonLibrary"><label className="srOnly" htmlFor="lessonSearch">Search lessons</label><input id="lessonSearch" placeholder="Search lessons" value={search} onChange={event => setSearch(event.target.value)} />{filtered.length === 0 && <p className="empty">No matching lessons.</p>}{filtered.map(item => <article className={lesson?.session.id === item.id ? 'lessonEntry selectedLesson' : 'lessonEntry'} key={item.id}><button onClick={() => onOpen(item.id)}><strong>{item.subject || `Lecture · ${new Date(item.createdAt).toLocaleDateString()}`}</strong><small>{new Date(item.createdAt).toLocaleString()} · {item.segmentCount} segments</small></button><a href={`${apiBase}/api/sessions/${item.id}/export?format=txt`} download>Export</a><button className="textDanger" onClick={() => { if(window.confirm('Delete this saved lesson and its transcript?')) onDelete(item.id); }}>Delete</button></article>)}</div><div className="lessonDetail">{lesson ? <><h2>{lesson.session.subject || lesson.concepts[0]?.label || 'Lecture transcript'}</h2><p className="muted">{new Date(lesson.session.createdAt).toLocaleString()} · {duration.toFixed(1)} s · {lesson.segments.length} segments</p>{lesson.concepts.length > 0 && <p>Concepts: {lesson.concepts.map(item => item.label).join(', ')}</p>}<h3>Transcript</h3><div className="lessonTranscript">{lesson.segments.map(item => <article key={item.id}><time>{item.start.toFixed(1)} s</time><p>{item.refinedText || item.text}{item.refinedText && <small> Refined</small>}</p>{item.refinedText && <details><summary>Raw transcription</summary><p>{item.text}</p></details>}{item.translatedText && <p className="translation">{item.translatedText}</p>}</article>)}</div><h3>Approved questions</h3>{lesson.questions.length ? lesson.questions.map(item => <p key={item.id}>{item.text}</p>) : <p className="empty">None saved.</p>}<h3>Visualizations</h3>{lesson.visualizations.length ? lesson.visualizations.map(item => <p key={item.id}>{item.visualizationId}</p>) : <p className="empty">None saved.</p>}</> : <p className="empty">Choose a lesson to review its transcript.</p>}</div></div></section>;
}
export default LessonsScreen;
