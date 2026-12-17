import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

type Props = { mass: number; force: number; acceleration: number; selectedElement: string; onSelect: (id: string) => void; onUnavailable: () => void };
type SceneObjects = { block: THREE.Mesh; forceArrow: THREE.ArrowHelper; renderer: THREE.WebGLRenderer; render: () => void };

function Newton3DScene({ mass, force, acceleration, selectedElement, onSelect, onUnavailable }: Props){
    const hostRef = useRef<HTMLDivElement>(null);
    const objectsRef = useRef<SceneObjects | null>(null);
    const onSelectRef = useRef(onSelect);
    useEffect(() => { onSelectRef.current = onSelect; }, [onSelect]);
    useEffect(() => {
        const host = hostRef.current;
        if(!host) return;
        let renderer: THREE.WebGLRenderer;
        try{
            renderer = new THREE.WebGLRenderer({ antialias: false, alpha: true, powerPreference: 'low-power' });
        }catch{
            onUnavailable();
            return;
        }
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
        host.appendChild(renderer.domElement);
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
        camera.position.set(4, 3, 6);
        const controls = new OrbitControls(camera, renderer.domElement);
        controls.enableDamping = false;
        controls.enablePan = false;
        controls.minDistance = 4;
        controls.maxDistance = 10;
        controls.target.set(0, 0.5, 0);
        controls.update();
        scene.add(new THREE.AmbientLight(0xffffff, 2));
        const block = new THREE.Mesh(new THREE.BoxGeometry(1.4, 1, 1), new THREE.MeshLambertMaterial({ color: 0x2e8056 }));
        block.position.y = 0.55;
        block.userData.elementId = 'block';
        scene.add(block);
        const floor = new THREE.Mesh(new THREE.PlaneGeometry(8, 5), new THREE.MeshLambertMaterial({ color: 0xe2eadc, side: THREE.DoubleSide }));
        floor.rotation.x = -Math.PI / 2;
        scene.add(floor);
        const forceArrow = new THREE.ArrowHelper(new THREE.Vector3(1, 0, 0), new THREE.Vector3(-2.4, 0.7, 0), 1.4, 0xb56a24, 0.3, 0.18);
        forceArrow.userData.elementId = 'forceArrow';
        scene.add(forceArrow);
        const raycaster = new THREE.Raycaster();
        const pointer = new THREE.Vector2();
        const render = () => renderer.render(scene, camera);
        const resize = () => {
            const width = Math.max(1, host.clientWidth);
            renderer.setSize(width, Math.max(180, Math.min(300, width * 0.62)), false);
            camera.aspect = renderer.domElement.width / renderer.domElement.height;
            camera.updateProjectionMatrix();
            render();
        };
        const choose = (event: PointerEvent) => {
            const rect = renderer.domElement.getBoundingClientRect();
            pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
            raycaster.setFromCamera(pointer, camera);
            const hit = raycaster.intersectObjects([block, forceArrow.line, forceArrow.cone])[0];
            if(hit) onSelectRef.current(hit.object === block ? 'block' : 'forceArrow');
        };
        renderer.domElement.addEventListener('pointerup', choose);
        controls.addEventListener('change', render);
        const observer = new ResizeObserver(resize);
        observer.observe(host);
        objectsRef.current = { block, forceArrow, renderer, render };
        resize();
        return () => {
            observer.disconnect();
            controls.dispose();
            renderer.domElement.removeEventListener('pointerup', choose);
            block.geometry.dispose();
            (block.material as THREE.Material).dispose();
            floor.geometry.dispose();
            (floor.material as THREE.Material).dispose();
            forceArrow.dispose();
            renderer.dispose();
            renderer.domElement.remove();
            objectsRef.current = null;
        };
    }, [onUnavailable]);
    useEffect(() => {
        const objects = objectsRef.current;
        if(!objects) return;
        objects.block.scale.set(Math.max(0.65, Math.min(1.7, mass / 10)), 1, 1);
        objects.block.position.x = Math.max(-0.4, Math.min(0.8, acceleration / 20));
        (objects.block.material as THREE.MeshLambertMaterial).color.setHex(selectedElement === 'block' || selectedElement === 'mass' ? 0xd38c32 : 0x2e8056);
        objects.forceArrow.setLength(Math.max(0.25, Math.min(2.2, force / 100)), 0.3, 0.18);
        objects.forceArrow.setColor(selectedElement === 'forceArrow' ? 0xe19b3f : 0xb56a24);
        objects.render();
    }, [mass, force, acceleration, selectedElement]);
    return <div ref={hostRef} className="threeScene" aria-label="Three-dimensional force and mass model. Select the block or force arrow with a pointer, or use the component list below." />;
}
export default Newton3DScene;
