export function ohmsCurrent(voltage: number, resistance: number): number{
    if(!Number.isFinite(voltage) || !Number.isFinite(resistance) || resistance <= 0) throw new RangeError('Resistance must be positive.');
    return voltage / resistance;
}

export function projectile(velocity: number, angleDegrees: number, gravity: number){
    if(![velocity, angleDegrees, gravity].every(Number.isFinite) || velocity < 0 || angleDegrees < 0 || angleDegrees > 90 || gravity <= 0) throw new RangeError('Invalid projectile parameters.');
    const angle = angleDegrees * Math.PI / 180;
    const flightTime = 2 * velocity * Math.sin(angle) / gravity;
    return {
        flightTime,
        range: velocity * Math.cos(angle) * flightTime,
        maximumHeight: (velocity * Math.sin(angle)) ** 2 / (2 * gravity),
        positionAt: (time: number) => ({
            x: velocity * Math.cos(angle) * time,
            y: Math.max(0, velocity * Math.sin(angle) * time - gravity * time ** 2 / 2),
        }),
    };
}

export function newtonAcceleration(force: number, mass: number): number{
    if(!Number.isFinite(force) || !Number.isFinite(mass) || mass <= 0) throw new RangeError('Mass must be positive.');
    return force / mass;
}

export function functionValue(kind: string, a: number, b: number, c: number, x: number): number{
    if(![a, b, c, x].every(Number.isFinite)) throw new RangeError('Coefficients must be finite.');
    if(kind === 'linear') return a * x + b;
    if(kind === 'quadratic') return a * x * x + b * x + c;
    throw new RangeError('Only linear and quadratic functions are supported.');
}

export type SortStep = { values: number[]; comparison: [number, number] | null; swapped: boolean };
export function bubbleSortSteps(input: number[]): SortStep[]{
    if(input.length < 2 || input.length > 20 || !input.every(Number.isFinite)) throw new RangeError('Use 2 to 20 finite numbers.');
    const values = [...input];
    const steps: SortStep[] = [{ values: [...values], comparison: null, swapped: false }];
    for(let end = values.length - 1; end > 0; end--){
        let changed = false;
        for(let index = 0; index < end; index++){
            const swapped = values[index] > values[index + 1];
            if(swapped){
                [values[index], values[index + 1]] = [values[index + 1], values[index]];
                changed = true;
            }
            steps.push({ values: [...values], comparison: [index, index + 1], swapped });
        }
        if(!changed) break;
    }
    return steps;
}
