export type LiveSource = 'microphone' | 'tab';
export type CaptureHandle = { sampleRate: number; stop: () => Promise<void>; pause: (paused: boolean) => void };

export async function openAudioCapture(source: LiveSource, onPcm: (pcm: ArrayBuffer) => void, onEnded: () => void): Promise<CaptureHandle>{
    if(!window.isSecureContext) throw new Error('Live audio requires HTTPS or localhost.');
    if(!navigator.mediaDevices) throw new Error('This browser does not support audio capture.');
    if(source === 'tab' && !navigator.mediaDevices.getDisplayMedia) throw new Error('Browser tab audio capture is unavailable here. Try desktop Chrome or Edge.');
    const stream = source === 'tab'
        ? await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true })
        : await navigator.mediaDevices.getUserMedia({ audio: true });
    const audioTrack = stream.getAudioTracks()[0];
    if(!audioTrack){
        stream.getTracks().forEach(track => track.stop());
        throw new Error('The selected tab did not provide audio. Choose a tab and enable Share tab audio.');
    }
    let stopped = false;
    let paused = false;
    audioTrack.addEventListener('ended', () => { if(!stopped) onEnded(); });
    if(source === 'tab') stream.getVideoTracks().forEach(track => track.addEventListener('ended', () => { if(!stopped) onEnded(); }));
    let audio: AudioContext | null = null;
    let input: MediaStreamAudioSourceNode | null = null;
    let processor: ScriptProcessorNode | null = null;
    try{
        audio = new AudioContext();
        await audio.resume();
        input = audio.createMediaStreamSource(new MediaStream([audioTrack]));
        processor = audio.createScriptProcessor(4096, 1, 1);
        processor.onaudioprocess = event => {
            if(stopped || paused) return;
            const samples = event.inputBuffer.getChannelData(0);
            const pcm = new Int16Array(samples.length);
            for(let index = 0; index < samples.length; index++){
                pcm[index] = Math.max(-1, Math.min(1, samples[index])) * 32767;
            }
            onPcm(pcm.buffer);
        };
        input.connect(processor);
        processor.connect(audio.destination);
        const context = audio;
        const sourceNode = input;
        const processorNode = processor;
        return {
            sampleRate: context.sampleRate,
            pause: value => { paused = value; },
            stop: async () => {
                if(stopped) return;
                stopped = true;
                processorNode.disconnect();
                sourceNode.disconnect();
                stream.getTracks().forEach(track => track.stop());
                await context.close();
            },
        };
    }catch(error){
        processor?.disconnect();
        input?.disconnect();
        stream.getTracks().forEach(track => track.stop());
        if(audio) await audio.close();
        throw error;
    }
}
