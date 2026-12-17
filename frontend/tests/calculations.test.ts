import assert from 'node:assert/strict';
import test from 'node:test';
import { bubbleSortSteps, functionValue, newtonAcceleration, ohmsCurrent, projectile } from '../src/features/visualize/calculations.ts';

test('Ohm and Newton calculations reject invalid denominators', () => {
    assert.equal(ohmsCurrent(12, 4), 3);
    assert.equal(newtonAcceleration(20, 5), 4);
    assert.throws(() => ohmsCurrent(12, 0));
    assert.throws(() => newtonAcceleration(20, 0));
});

test('projectile values follow ideal kinematics', () => {
    const motion = projectile(10, 45, 9.81);
    assert.ok(Math.abs(motion.range - 100 / 9.81) < 1e-10);
    assert.ok(Math.abs(motion.positionAt(motion.flightTime).y) < 1e-9);
});

test('linear and quadratic evaluation is restricted', () => {
    assert.equal(functionValue('linear', 2, 3, 0, 4), 11);
    assert.equal(functionValue('quadratic', 1, -2, 1, 1), 0);
    assert.throws(() => functionValue('sin', 1, 0, 0, 1));
});

test('bubble sort steps preserve input and end sorted', () => {
    const input = [5, 2, 4, 1];
    const steps = bubbleSortSteps(input);
    assert.deepEqual(input, [5, 2, 4, 1]);
    assert.deepEqual(steps.at(-1)?.values, [1, 2, 4, 5]);
    assert.ok(steps.some(step => step.swapped));
});
