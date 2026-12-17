import assert from 'node:assert/strict';
import test from 'node:test';
import { extractSceneMentions, validateSceneMention } from '../src/features/visualize/sceneConfig.ts';
import { useSceneStore } from '../src/features/visualize/sceneStore.ts';

test('extracts supported lecture values with evidence', () => {
    const circuit = extractSceneMentions('A 12-volt battery and a 6-ohm resistor are connected.', 'one')[0];
    assert.equal(circuit.visualizationId, 'ohms-law');
    assert.equal(circuit.params.voltage.value, 12);
    assert.equal(circuit.params.resistance.value, 6);
    const force = extractSceneMentions('A 2-kilogram object experiences 10 newtons of force.', 'two')[0];
    assert.equal(force.params.mass.value, 2);
    assert.equal(force.params.force.value, 10);
    const launch = extractSceneMentions('The projectile launches at 45 degrees and 20 m/s.', 'three')[0];
    assert.equal(launch.params.angle.value, 45);
    assert.equal(launch.params.velocity.value, 20);
});

test('quadratic coefficients are parsed without executing expressions', () => {
    const equation = extractSceneMentions('The graph is y = 2x² - 3x + 1.', 'four')[0];
    assert.deepEqual(Object.fromEntries(Object.entries(equation.params).map(([key, item]) => [key, item.value])), { functionType: 'quadratic', a: 2, b: -3, c: 1 });
    assert.equal(extractSceneMentions('Please evaluate alert(1).', 'five').length, 0);
    const linear = extractSceneMentions('The linear graph is y = -2x + 3.', 'linear')[0];
    assert.equal(linear.params.functionType.value, 'linear');
    assert.equal(linear.params.a.value, -2);
    assert.equal(linear.params.b.value, 3);
});

test('sorting list is taken from finalized lecture text', () => {
    const sorting = extractSceneMentions('Bubble sort the array 8, 3, 6, 1, 5.', 'sort')[0];
    assert.equal(sorting.visualizationId, 'sorting-algorithms');
    assert.equal(sorting.arrayInput, '8, 3, 6, 1, 5');
});

test('rejects values outside a supported scene range', () => {
    const mention = extractSceneMentions('The circuit uses a 120-volt battery and a 6-ohm resistor.', 'six')[0];
    const validated = validateSceneMention(mention, [{ name: 'voltage', min: 0, max: 24 }, { name: 'resistance', min: 1, max: 1000 }]);
    assert.equal(validated.params.voltage, undefined);
    assert.equal(validated.params.resistance.value, 6);
});

test('manual changes remain in place after later lecture mentions', () => {
    useSceneStore.getState().resetScene('ohms-law');
    const first = extractSceneMentions('A 12-volt battery and a 6-ohm resistor.', 'seven')[0];
    useSceneStore.getState().applyMention(first);
    useSceneStore.getState().setParameter('ohms-law', 'voltage', 9);
    const later = extractSceneMentions('A 5-volt battery and a 3-ohm resistor.', 'eight')[0];
    useSceneStore.getState().applyMention(later);
    const scene = useSceneStore.getState().scenes['ohms-law'];
    assert.equal(scene.params.voltage, 9);
    assert.equal(scene.params.resistance, 3);
});
