function App() {
    return (
        <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-slate-950 p-8 text-slate-100">
            <h1 className="text-3xl font-bold">AralAccess</h1>
            <p className="text-slate-400">Phase 1 scaffold — Live Visual Communication is not implemented yet.</p>
            <ul className="list-inside list-disc text-sm text-slate-500">
                <li>Frontend: React + TypeScript + Vite + Tailwind CSS + Zustand + JSXGraph + math.js</li>
                <li>Backend: FastAPI + WebSocket + faster-whisper + Argos Translate + NVIDIA API</li>
            </ul>
        </main>
    );
}

export default App;