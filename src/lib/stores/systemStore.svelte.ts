import { fetchSystemCapabilities, refreshSystemCapabilities } from '$lib/api/systemClient';
import type { SystemCapabilities } from '$lib/types/system';

class SystemCapabilityStore {
	capabilities = $state<SystemCapabilities | null>(null);
	isLoading = $state(false);
	backendConnected = $state(false);
	lastChecked = $state<Date | null>(null);
	isModalOpen = $state(false);

	// Fallback simulated host capabilities when backend is not actively polling
	private defaultFallback(): SystemCapabilities {
		return {
			timestamp: Date.now() / 1000,
			hostname: typeof window !== 'undefined' ? window.location.hostname : 'localhost',
			os_name: typeof navigator !== 'undefined' ? navigator.platform : 'Unknown OS',
			os_version: 'Client Web Platform',
			ffmpeg_available: false,
			ffmpeg_version: null,
			ffmpeg_status: 'UNAVAILABLE',
			ffprobe_available: false,
			ffprobe_status: 'UNAVAILABLE',
			active_encoding_method: 'CLIENT / BROWSER PROXY',
			active_encoding_summary: 'Backend offline; client WebCodecs and canvas proxy encoding active',
			nvenc_hardware_acceleration: 'UNAVAILABLE',
			gpu: {
				detected: false,
				name: null,
				driver_version: null,
				vram_total_mb: null,
				vram_free_mb: null,
				status: 'UNAVAILABLE'
			},
			cpu: {
				model: typeof navigator !== 'undefined' ? `Host Core (${navigator.hardwareConcurrency || 4} threads)` : 'Multi-core CPU',
				architecture: 'x86_64',
				physical_cores: typeof navigator !== 'undefined' ? Math.max(1, Math.floor((navigator.hardwareConcurrency || 4) / 2)) : 4,
				logical_cores: typeof navigator !== 'undefined' ? (navigator.hardwareConcurrency || 4) : 8,
				utilization_percent: null,
				status: 'AVAILABLE'
			},
			memory: {
				total_mb: 8192,
				available_mb: 4096,
				used_mb: 4096,
				percent_used: 50.0,
				status: 'AVAILABLE'
			},
			whisper: {
				installed: false,
				version: null,
				torch_available: false,
				cuda_acceleration: false,
				status: 'UNAVAILABLE',
				available_models: []
			},
			encoders: {
				libx264: { name: 'libx264', codec: 'H.264 / AVC', type: 'software', status: 'UNAVAILABLE', description: 'CPU software encoder' },
				libx265: { name: 'libx265', codec: 'HEVC / H.265', type: 'software', status: 'UNAVAILABLE', description: 'CPU software encoder' },
				h264_nvenc: { name: 'h264_nvenc', codec: 'H.264 / AVC', type: 'hardware', status: 'UNAVAILABLE', description: 'NVIDIA GPU encoder' },
				hevc_nvenc: { name: 'hevc_nvenc', codec: 'HEVC / H.265', type: 'hardware', status: 'UNAVAILABLE', description: 'NVIDIA GPU encoder' },
				prores: { name: 'prores', codec: 'Apple ProRes', type: 'software', status: 'UNAVAILABLE', description: 'ProRes 422 codec' },
				aac: { name: 'aac', codec: 'AAC', type: 'software', status: 'UNAVAILABLE', description: 'Audio codec' }
			},
			supported_input_formats: ['.mp4', '.mov', '.webm'],
			supported_output_containers: ['.mp4', '.webm'],
			max_recommended_input_resolution: '1080p FHD (1920×1080) @ 30 FPS'
		};
	}

	constructor() {
		if (typeof window !== 'undefined') {
			this.check();
		}
	}

	async check() {
		this.isLoading = true;
		try {
			const res = await fetchSystemCapabilities();
			if (res) {
				this.capabilities = res;
				this.backendConnected = true;
			} else {
				this.capabilities = this.defaultFallback();
				this.backendConnected = false;
			}
			this.lastChecked = new Date();
		} catch {
			this.capabilities = this.defaultFallback();
			this.backendConnected = false;
		} finally {
			this.isLoading = false;
		}
	}

	async refresh() {
		this.isLoading = true;
		try {
			const res = await refreshSystemCapabilities();
			if (res) {
				this.capabilities = res;
				this.backendConnected = true;
			} else {
				await this.check();
			}
			this.lastChecked = new Date();
		} catch {
			await this.check();
		} finally {
			this.isLoading = false;
		}
	}

	openModal() {
		this.isModalOpen = true;
	}

	closeModal() {
		this.isModalOpen = false;
	}

	// Derived honest encoder display label
	get encoderLabel(): string {
		if (!this.capabilities) return 'DETECTING...';
		if (this.capabilities.nvenc_hardware_acceleration === 'AVAILABLE') {
			return 'NVENC READY (GPU)';
		}
		if (this.capabilities.ffmpeg_available && this.capabilities.encoders?.libx264?.status === 'AVAILABLE') {
			return 'CPU ENCODER (libx264)';
		}
		if (this.capabilities.ffmpeg_available) {
			return 'SOFTWARE ENCODING (CPU)';
		}
		if (this.backendConnected) {
			return 'SOFTWARE (HOST CPU)';
		}
		return 'SOFTWARE (BROWSER)';
	}

	get isHardwareAccelerated(): boolean {
		return this.capabilities?.nvenc_hardware_acceleration === 'AVAILABLE';
	}
}

export const system = new SystemCapabilityStore();
