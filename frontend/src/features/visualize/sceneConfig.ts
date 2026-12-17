export type MentionedValue = { value: number | string; evidence: string };
export type SceneMention = { visualizationId: string; params: Record<string, MentionedValue>; segmentId: string; arrayInput?: string };

function numberAfter(text: string, pattern: RegExp): MentionedValue | null{
    const match = pattern.exec(text);
    if(!match) return null;
    const value = Number(match[1]);
    return Number.isFinite(value) ? { value, evidence: match[0] } : null;
}

function add(params: Record<string, MentionedValue>, name: string, value: MentionedValue | null){
    if(value) params[name] = value;
}

export function extractSceneMentions(text: string, segmentId: string): SceneMention[]{
    const mentions: SceneMention[] = [];
    const electrical: Record<string, MentionedValue> = {};
    if(/\b(volt|voltage|boltahe|ohm|resistor|resistance|circuit|battery|baterya|sirkito)\b/i.test(text)){
        add(electrical, 'voltage', numberAfter(text, /\b(\d+(?:\.\d+)?)\s*(?:-|\s)*(?:volt(?:s)?|v\b|boltahe)/i) || numberAfter(text, /\b(?:voltage|boltahe)\s*(?:is|of|ay|=)?\s*(\d+(?:\.\d+)?)/i));
        add(electrical, 'resistance', numberAfter(text, /\b(\d+(?:\.\d+)?)\s*(?:-|\s)*(?:ohms?|Ω|resistance|resistansiya)/i) || numberAfter(text, /\b(?:resistance|resistansiya)\s*(?:is|of|ay|=)?\s*(\d+(?:\.\d+)?)/i));
    }
    if(Object.keys(electrical).length) mentions.push({ visualizationId: 'ohms-law', params: electrical, segmentId });
    const newton: Record<string, MentionedValue> = {};
    if(/\b(force|newton|mass|kilogram|kg|puwersa|masa)\b/i.test(text)){
        add(newton, 'mass', numberAfter(text, /\b(\d+(?:\.\d+)?)\s*(?:-|\s)*(?:kilograms?|kg|kilo(?:gramo)?)/i) || numberAfter(text, /\b(?:mass|masa)\s*(?:is|of|ay|=)?\s*(\d+(?:\.\d+)?)/i));
        add(newton, 'force', numberAfter(text, /\b(\d+(?:\.\d+)?)\s*(?:-|\s)*(?:newtons?|N\b)/i) || numberAfter(text, /\b(?:force|puwersa)\s*(?:is|of|ay|=)?\s*(\d+(?:\.\d+)?)/i));
    }
    if(Object.keys(newton).length) mentions.push({ visualizationId: 'newtons-laws', params: newton, segmentId });
    const projectile: Record<string, MentionedValue> = {};
    if(/\b(projectile|launch|trajectory|proyektil|anggulo|velocity|bilis)\b/i.test(text)){
        add(projectile, 'angle', numberAfter(text, /\b(\d+(?:\.\d+)?)\s*(?:-|\s)*(?:degrees?|°)/i) || numberAfter(text, /\b(?:angle|anggulo)\s*(?:is|of|ay|=)?\s*(\d+(?:\.\d+)?)/i));
        add(projectile, 'velocity', numberAfter(text, /\b(\d+(?:\.\d+)?)\s*(?:m\/s|meters? per second)/i) || numberAfter(text, /\b(?:velocity|speed|bilis)\s*(?:is|of|ay|=)?\s*(\d+(?:\.\d+)?)/i));
    }
    if(Object.keys(projectile).length) mentions.push({ visualizationId: 'projectile-motion', params: projectile, segmentId });
    const math: Record<string, MentionedValue> = {};
    const equation = /\by\s*=\s*([+-]?\d*(?:\.\d+)?)x(?:\^?2|²)\s*([+-]\s*\d+(?:\.\d+)?)x\s*([+-]\s*\d+(?:\.\d+)?)/i.exec(text);
    if(equation){
        math.functionType = { value: 'quadratic', evidence: equation[0] };
        math.a = { value: equation[1] === '' || equation[1] === '+' ? 1 : equation[1] === '-' ? -1 : Number(equation[1]), evidence: equation[0] };
        math.b = { value: Number(equation[2].replace(/\s/g, '')), evidence: equation[0] };
        math.c = { value: Number(equation[3].replace(/\s/g, '')), evidence: equation[0] };
    }else{
        const linear = /\by\s*=\s*([+-]?\d*(?:\.\d+)?)x\s*([+-]\s*\d+(?:\.\d+)?)/i.exec(text);
        if(linear){
            math.functionType = { value: 'linear', evidence: linear[0] };
            math.a = { value: linear[1] === '' || linear[1] === '+' ? 1 : linear[1] === '-' ? -1 : Number(linear[1]), evidence: linear[0] };
            math.b = { value: Number(linear[2].replace(/\s/g, '')), evidence: linear[0] };
        }
    }
    if(Object.keys(math).length) mentions.push({ visualizationId: 'math-functions', params: math, segmentId });
    const arrayMatch = /\b(?:sort|array|list)\b[^\d-]{0,20}((?:-?\d+\s*,\s*){3,11}-?\d+)/i.exec(text);
    if(arrayMatch){
        const values = arrayMatch[1].split(',').map(item => Number(item.trim()));
        if(values.length <= 12 && values.every(value => Number.isFinite(value) && Math.abs(value) <= 1000)) mentions.push({
            visualizationId: 'sorting-algorithms',
            params: { arraySize: { value: values.length, evidence: arrayMatch[0] } },
            arrayInput: values.join(', '),
            segmentId,
        });
    }
    return mentions;
}

export function validateSceneMention(mention: SceneMention, specs: { name: string; min: number | null; max: number | null; options?: string[] }[]): SceneMention{
    const params: Record<string, MentionedValue> = {};
    for(const spec of specs){
        const candidate = mention.params[spec.name];
        if(!candidate) continue;
        if(typeof candidate.value === 'number' && Number.isFinite(candidate.value) && (spec.min === null || candidate.value >= spec.min) && (spec.max === null || candidate.value <= spec.max)) params[spec.name] = candidate;
        if(typeof candidate.value === 'string' && spec.options?.includes(candidate.value)) params[spec.name] = candidate;
    }
    return { ...mention, params };
}
