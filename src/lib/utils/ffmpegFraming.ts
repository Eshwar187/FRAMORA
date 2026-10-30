import type { AspectRatioType, FramingSettings, VideoClip } from '$lib/types/editor';

export interface FfmpegFramingResult {
	sourceWidth: number;
	sourceHeight: number;
	targetAspectRatio: AspectRatioType;
	cropWidth: number;
	cropHeight: number;
	cropX: number;
	cropY: number;
	scale: number;
	panXPercent: number;
	panYPercent: number;
	ffmpegFilterString: string;
	exportResolution: string;
}

/**
 * Calculates exact pixel-accurate FFmpeg crop and scale coordinates
 * matching the visual preview viewport transform.
 *
 * Visual Preview Transform Model:
 * - When target aspect ratio is chosen (e.g. 9:16):
 *   The frame window covers the source video centered.
 * - Zoom (scale >= 1.0):
 *   Magnifies the frame by dividing crop window dimensions by scale.
 * - PanX (-50% to +50%):
 *   Shifts the window horizontally across the available source width margin.
 * - PanY (-50% to +50%):
 *   Shifts the window vertically across the available source height margin.
 */
export function calculateFfmpegFraming(
	clip: VideoClip | null,
	framing: FramingSettings
): FfmpegFramingResult {
	const srcW = clip?.width || 1920;
	const srcH = clip?.height || 1080;
	const scale = Math.max(1.0, Math.min(3.0, framing.scale || 1.0));
	const panX = Math.max(-50, Math.min(50, framing.panX || 0));
	const panY = Math.max(-50, Math.min(50, framing.panY || 0));

	let targetRatio = 9 / 16;
	let exportRes = '1080:1920';

	switch (framing.aspectRatio) {
		case '9:16':
			targetRatio = 9 / 16;
			exportRes = '1080:1920';
			break;
		case '16:9':
			targetRatio = 16 / 9;
			exportRes = '1920:1080';
			break;
		case '1:1':
			targetRatio = 1 / 1;
			exportRes = '1080:1080';
			break;
		case '4:5':
			targetRatio = 4 / 5;
			exportRes = '1080:1350';
			break;
	}

	const srcRatio = srcW / srcH;

	// Compute base crop dimensions that fill target aspect ratio
	let baseCropW: number;
	let baseCropH: number;

	if (srcRatio > targetRatio) {
		// Source is wider than target -> fit height, crop width
		baseCropH = srcH;
		baseCropW = Math.round(srcH * targetRatio);
	} else {
		// Source is taller than target -> fit width, crop height
		baseCropW = srcW;
		baseCropH = Math.round(srcW / targetRatio);
	}

	// Apply punch-in scale (zoom divides crop size to zoom into a smaller sub-rect)
	const actualCropW = Math.max(16, Math.min(srcW, Math.round(baseCropW / scale)));
	const actualCropH = Math.max(16, Math.min(srcH, Math.round(baseCropH / scale)));

	// Available margins for panning
	const maxPanMarginX = Math.max(0, srcW - actualCropW);
	const maxPanMarginY = Math.max(0, srcH - actualCropH);

	// Normalized pan (-50 to +50 -> 0.0 to 1.0, centered at 0.5)
	const normalizedX = (panX + 50) / 100;
	// For vertical: panY > 0 means panning down / moving view up
	const normalizedY = (panY + 50) / 100;

	// Exact pixel offsets (must be even for FFmpeg YUV420p)
	let cropX = Math.round(maxPanMarginX * normalizedX);
	let cropY = Math.round(maxPanMarginY * normalizedY);

	// Ensure even integers for video encoding standards
	cropX = cropX - (cropX % 2);
	cropY = cropY - (cropY % 2);
	const evenCropW = actualCropW - (actualCropW % 2);
	const evenCropH = actualCropH - (actualCropH % 2);

	const ffmpegFilterString = `crop=${evenCropW}:${evenCropH}:${cropX}:${cropY},scale=${exportRes}`;

	return {
		sourceWidth: srcW,
		sourceHeight: srcH,
		targetAspectRatio: framing.aspectRatio,
		cropWidth: evenCropW,
		cropHeight: evenCropH,
		cropX,
		cropY,
		scale,
		panXPercent: panX,
		panYPercent: panY,
		ffmpegFilterString,
		exportResolution: exportRes
	};
}
