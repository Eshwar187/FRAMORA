/**
 * Extracts real audio waveform data from an imported File or audio/video URL
 * using the standard browser Web Audio API.
 * Never fabricates fake peaks if audio track is missing or invalid.
 */
export async function extractRealAudioWaveform(
	source: File | Blob | string,
	samplesCount = 160
): Promise<{ waveform: number[]; success: boolean }> {
	if (typeof window === 'undefined') {
		return { waveform: [], success: false };
	}

	try {
		let arrayBuffer: ArrayBuffer;

		if (source instanceof Blob) {
			arrayBuffer = await source.arrayBuffer();
		} else {
			// Fetch from URL
			const response = await fetch(source);
			if (!response.ok) {
				return { waveform: [], success: false };
			}
			arrayBuffer = await response.arrayBuffer();
		}

		const AudioContextClass = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
		if (!AudioContextClass) {
			return { waveform: [], success: false };
		}

		const audioCtx = new AudioContextClass();
		let audioBuffer: AudioBuffer;

		try {
			audioBuffer = await audioCtx.decodeAudioData(arrayBuffer);
		} catch (decodeErr) {
			await audioCtx.close();
			// No audio track or unsupported codec in container
			return { waveform: [], success: false };
		}

		const channelData = audioBuffer.getChannelData(0); // Left/Mono channel
		const totalLength = channelData.length;
		const blockSize = Math.floor(totalLength / samplesCount);
		const peaks: number[] = [];

		for (let i = 0; i < samplesCount; i++) {
			const start = i * blockSize;
			let max = 0;
			for (let j = 0; j < blockSize; j++) {
				const val = Math.abs(channelData[start + j] || 0);
				if (val > max) max = val;
			}
			// Convert normalized float (0..1) to integer scale (4..100)
			const peakVal = Math.max(4, Math.min(100, Math.round(max * 100)));
			peaks.push(peakVal);
		}

		await audioCtx.close();
		return { waveform: peaks, success: true };
	} catch (err) {
		console.warn('Real audio waveform extraction unavailable for this media:', err);
		return { waveform: [], success: false };
	}
}

/**
 * Format time in seconds to cinematic timecode HH:MM:SS:FF or MM:SS:FF
 */
export function formatTimecode(seconds: number, fps = 30): string {
	if (isNaN(seconds) || seconds < 0) seconds = 0;
	const h = Math.floor(seconds / 3600);
	const m = Math.floor((seconds % 3600) / 60);
	const s = Math.floor(seconds % 60);
	const f = Math.floor((seconds % 1) * fps);

	const mm = String(m).padStart(2, '0');
	const ss = String(s).padStart(2, '0');
	const ff = String(f).padStart(2, '0');

	if (h > 0) {
		const hh = String(h).padStart(2, '0');
		return `${hh}:${mm}:${ss}:${ff}`;
	}
	return `${mm}:${ss}:${ff}`;
}

/**
 * Format time to standard MM:SS
 */
export function formatDuration(seconds: number): string {
	if (isNaN(seconds) || seconds < 0) seconds = 0;
	const m = Math.floor(seconds / 60);
	const s = Math.floor(seconds % 60);
	return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}
