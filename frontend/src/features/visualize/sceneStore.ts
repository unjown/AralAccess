import { create } from 'zustand';
import type { SceneMention } from './sceneConfig';

export type SceneState = {
    params: Record<string, number | string>;
    evidence: Record<string, string>;
    userOverrides: string[];
    elementId: string;
    question: string;
    sortInput: string;
    sortIndex: number;
    playing: boolean;
};
const initialScene = (): SceneState => ({ params: {}, evidence: {}, userOverrides: [], elementId: '', question: '', sortInput: '8, 3, 6, 1, 5', sortIndex: 0, playing: false });
type SceneStore = {
    scenes: Record<string, SceneState>;
    setScene: (id: string, update: Partial<SceneState>) => void;
    setParameter: (id: string, name: string, value: number | string) => void;
    setSortInput: (id: string, value: string) => void;
    applyMention: (mention: SceneMention) => void;
    resetScene: (id: string) => void;
};
export const useSceneStore = create<SceneStore>((set) => ({
    scenes: {},
    setScene: (id, update) => set(state => ({ scenes: { ...state.scenes, [id]: { ...(state.scenes[id] || initialScene()), ...update } } })),
    setParameter: (id, name, value) => set(state => {
        const scene = state.scenes[id] || initialScene();
        return { scenes: { ...state.scenes, [id]: {
            ...scene,
            params: { ...scene.params, [name]: value },
            userOverrides: scene.userOverrides.includes(name) ? scene.userOverrides : [...scene.userOverrides, name],
        } } };
    }),
    setSortInput: (id, value) => set(state => {
        const scene = state.scenes[id] || initialScene();
        return { scenes: { ...state.scenes, [id]: { ...scene, sortInput: value, sortIndex: 0, playing: false, userOverrides: scene.userOverrides.includes('sortInput') ? scene.userOverrides : [...scene.userOverrides, 'sortInput'] } } };
    }),
    applyMention: mention => set(state => {
        const scene = state.scenes[mention.visualizationId] || initialScene();
        const params = { ...scene.params };
        const evidence = { ...scene.evidence };
        for(const [name, candidate] of Object.entries(mention.params)){
            if(scene.userOverrides.includes(name)) continue;
            params[name] = candidate.value;
            evidence[name] = candidate.evidence;
        }
        const sortInput = mention.arrayInput && !scene.userOverrides.includes('sortInput') ? mention.arrayInput : scene.sortInput;
        return { scenes: { ...state.scenes, [mention.visualizationId]: { ...scene, params, evidence, sortInput, sortIndex: sortInput !== scene.sortInput ? 0 : scene.sortIndex } } };
    }),
    resetScene: id => set(state => ({ scenes: { ...state.scenes, [id]: initialScene() } })),
}));
export { initialScene };
