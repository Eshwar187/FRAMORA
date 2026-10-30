export type CapabilityStatus =
	| 'AVAILABLE'
	| 'UNAVAILABLE'
	| 'DETECTING'
	| 'NOT TESTED'
	| 'DEGRADED'
	| 'UNKNOWN';

export interface EncoderDetail {
	name: string;
	codec: string;
	type: 'hardware' | 'software';
	status: CapabilityStatus;
	description: string;
}

export interface GPUInfo {
	detected: boolean;
	name: string | null;
	driver_version: string | null;
	vram_total_mb: number | null;
	vram_free_mb: number | null;
	status: CapabilityStatus;
}

export interface CPUInfo {
	model: string;
	architecture: string;
	physical_cores: number;
	logical_cores: number;
	utilization_percent: number | null;
	status: CapabilityStatus;
}

export interface MemoryInfo {
	total_mb: number;
	available_mb: number;
	used_mb: number;
	percent_used: number;
	status: CapabilityStatus;
}

export interface WhisperInfo {
	installed: boolean;
	version: string | null;
	torch_available: boolean;
	cuda_acceleration: boolean;
	status: CapabilityStatus;
	available_models: string[];
}

export interface SystemCapabilities {
	timestamp: number;
	hostname: string;
	os_name: string;
	os_version: string;
	ffmpeg_available: boolean;
	ffmpeg_version: string | null;
	ffmpeg_status: CapabilityStatus;
	ffprobe_available: boolean;
	ffprobe_status: CapabilityStatus;
	active_encoding_method: string;
	active_encoding_summary: string;
	nvenc_hardware_acceleration: CapabilityStatus;
	gpu: GPUInfo;
	cpu: CPUInfo;
	memory: MemoryInfo;
	whisper: WhisperInfo;
	encoders: Record<string, EncoderDetail>;
	supported_input_formats: string[];
	supported_output_containers: string[];
	max_recommended_input_resolution: string;
}
