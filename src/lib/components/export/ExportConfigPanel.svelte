<script lang="ts">
	import { exporter } from '$lib/stores/exportStore.svelte';
	import { editor } from '$lib/stores/editorStore.svelte';
	import type { ExportAspectRatio, ExportResolution } from '$lib/types/export';
	import { 
		Download, Sliders, Smartphone, Monitor, Film, 
		Layers, Shield, Volume2, Sparkles, Check, Info 
	} from 'lucide-svelte';

	interface Props {
		onDispatch: () => void;
	}

	let { onDispatch }: Props = $props();

	let customFileName = $state('FRAMORA_SHORT_MASTER');

	const aspectOptions: Array<{ id: ExportAspectRatio; label: string; desc: string }> = [
		{ id: '9:16', label: '9:16 Vertical Short', desc: 'TikTok, Reels, Shorts' },
		{ id: '16:9', label: '16:9 Landscape', desc: 'YouTube Cinema' },
		{ id: 'source', label: 'Source Aspect', desc: 'Match original frame' }
	];

	const resolutionOptions: Array<{ id: ExportResolution; label: string; badge: string }> = [
		{ id: '1080x1920', label: '1080 × 1920 (FHD)', badge: 'Recommended' },
		{ id: '2160x3840', label: '2160 × 3840 (4K UHD)', badge: 'Master' },
		{ id: '1920x1080', label: '1920 × 1080 (Cinema)', badge: 'Landscape' },
		{ id: 'source', label: 'Original Resolution', badge: 'Passthrough' }
	];
</script>

<div class="export-config-panel">
	<div class="panel-header">
		<div class="header-left">
			<Sliders size={14} class="sec-icon" />
			<span class="panel-title">MASTER EXPORT CONFIGURATION</span>
		</div>
		<span class="est-badge">Est: ~{exporter.estimatedOutputSizeMB}</span>
	</div>

	<!-- File Output Name -->
	<div class="config-section">
		<span class="section-label">OUTPUT ASSET TITLE</span>
		<div class="title-input-box">
			<Film size={13} class="input-icon" />
			<input
				type="text"
				bind:value={customFileName}
				class="title-input"
				placeholder="FRAMORA_SHORT_MASTER"
			/>
			<span class="ext-tag">.{exporter.videoCodec === 'prores' ? 'mov' : 'mp4'}</span>
		</div>
	</div>

	<!-- Aspect Ratio Selector -->
	<div class="config-section">
		<span class="section-label">TARGET ASPECT RATIO</span>
		<div class="aspect-grid">
			{#each aspectOptions as opt}
				<button
					type="button"
					class="aspect-card"
					class:active={exporter.targetAspect === opt.id}
					onclick={() => (exporter.targetAspect = opt.id)}
				>
					<div class="aspect-title">{opt.label}</div>
					<div class="aspect-desc">{opt.desc}</div>
				</button>
			{/each}
		</div>
	</div>

	<!-- Resolution Selector -->
	<div class="config-section">
		<span class="section-label">OUTPUT RESOLUTION & CONTAINER</span>
		<select
			bind:value={exporter.targetResolution}
			class="tech-select"
			aria-label="Export Resolution"
		>
			{#each resolutionOptions as res}
				<option value={res.id}>{res.label} • [{res.badge}]</option>
			{/each}
		</select>
	</div>

	<!-- Video & Audio Codec Specs -->
	<div class="two-col-grid">
		<div class="config-unit">
			<span class="section-label">FRAME RATE</span>
			<div class="toggle-group">
				<button
					type="button"
					class="toggle-chip"
					class:active={exporter.targetFps === 60}
					onclick={() => (exporter.targetFps = 60)}
				>
					60 FPS (Fluid)
				</button>
				<button
					type="button"
					class="toggle-chip"
					class:active={exporter.targetFps === 30}
					onclick={() => (exporter.targetFps = 30)}
				>
					30 FPS (Film)
				</button>
			</div>
		</div>

		<div class="config-unit">
			<span class="section-label">ENCODING ENGINE</span>
			<select
				bind:value={exporter.videoCodec}
				class="tech-select"
				aria-label="Video Codec"
			>
				<option value="h264">H.264 / AVC (NVENC)</option>
				<option value="hevc">HEVC / H.265 (High Efficiency)</option>
				<option value="prores">Apple ProRes 422 (Broadcast)</option>
			</select>
		</div>
	</div>

	<!-- Checkbox Toggles: Captions & Audio -->
	<div class="config-section toggles-box">
		<label class="toggle-row">
			<div class="toggle-info">
				<span class="toggle-title">Burn-In Vector Captions</span>
				<span class="toggle-sub">Rasterize kinetic typography with sub-frame lip sync</span>
			</div>
			<input
				type="checkbox"
				bind:checked={exporter.burnCaptions}
				class="tech-checkbox"
			/>
		</label>

		<label class="toggle-row">
			<div class="toggle-info">
				<span class="toggle-title">Preserve Original 24-bit Audio</span>
				<span class="toggle-sub">Demuxed 48kHz audio track without dynamic range compression</span>
			</div>
			<input
				type="checkbox"
				bind:checked={exporter.preserveOriginalAudio}
				class="tech-checkbox"
			/>
		</label>
	</div>

	<!-- Bitrate Slider -->
	<div class="config-section">
		<div class="label-with-val">
			<span class="section-label">TARGET CBR BITRATE</span>
			<span class="val-pill">{exporter.bitrateMbps} Mbps</span>
		</div>
		<input
			type="range"
			min="8"
			max="50"
			step="2"
			bind:value={exporter.bitrateMbps}
			class="custom-slider"
		/>
	</div>

	<!-- Primary Dispatch CTA Button -->
	<button
		type="button"
		class="btn-primary dispatch-render-btn"
		onclick={() => {
			exporter.dispatchRender(customFileName);
			onDispatch();
		}}
		disabled={exporter.isSubmitting}
	>
		<Sparkles size={16} />
		<span>DISPATCH FFMPEG RENDER JOB</span>
	</button>
</div>

<style>
	.export-config-panel {
		background: #08080d;
		border: 1px solid var(--border-medium);
		border-radius: 6px;
		padding: 1rem 1.25rem;
		display: flex;
		flex-direction: column;
		gap: 0.9rem;
	}

	.panel-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		border-bottom: 1px solid var(--border-subtle);
		padding-bottom: 0.5rem;
	}

	.header-left {
		display: flex;
		align-items: center;
		gap: 0.45rem;
	}

	:global(.sec-icon) {
		color: var(--color-lime);
	}

	.panel-title {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 800;
		color: var(--color-lime);
		letter-spacing: 0.08em;
	}

	.est-badge {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		background: #111118;
		border: 1px solid var(--border-subtle);
		padding: 2px 7px;
		border-radius: 3px;
	}

	.config-section {
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
	}

	.section-label {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		font-weight: 700;
		letter-spacing: 0.06em;
	}

	.title-input-box {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		background: #0f0f18;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		padding: 6px 10px;
	}

	.title-input-box:focus-within {
		border-color: var(--color-lime);
	}

	:global(.input-icon) {
		color: var(--text-muted);
	}

	.title-input {
		flex: 1;
		background: transparent;
		border: none;
		outline: none;
		color: #fff;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 700;
	}

	.ext-tag {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-muted);
	}

	.aspect-grid {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 0.4rem;
	}

	.aspect-card {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		padding: 7px 8px;
		text-align: left;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.aspect-card:hover {
		border-color: var(--border-medium);
	}

	.aspect-card.active {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.08);
	}

	.aspect-title {
		font-family: var(--font-display);
		font-size: 0.75rem;
		font-weight: 700;
		color: #fff;
	}

	.aspect-card.active .aspect-title {
		color: var(--color-lime);
	}

	.aspect-desc {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-muted);
	}

	.tech-select {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		color: #fff;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		padding: 6px 10px;
		border-radius: 4px;
		outline: none;
		cursor: pointer;
	}

	.tech-select:focus {
		border-color: var(--color-lime);
	}

	.two-col-grid {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.65rem;
	}

	.config-unit {
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
	}

	.toggle-group {
		display: flex;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		overflow: hidden;
	}

	.toggle-chip {
		flex: 1;
		background: #11111a;
		border: none;
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		padding: 6px 4px;
		cursor: pointer;
	}

	.toggle-chip.active {
		background: var(--color-lime);
		color: #000;
	}

	.toggles-box {
		background: #0d0d14;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		padding: 0.65rem 0.85rem;
		gap: 0.5rem;
	}

	.toggle-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		cursor: pointer;
	}

	.toggle-info {
		display: flex;
		flex-direction: column;
	}

	.toggle-title {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		color: #fff;
	}

	.toggle-sub {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-muted);
	}

	.tech-checkbox {
		accent-color: var(--color-lime);
		cursor: pointer;
		width: 16px;
		height: 16px;
	}

	.label-with-val {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.val-pill {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		color: var(--color-lime);
	}

	.custom-slider {
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	.dispatch-render-btn {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 0.5rem;
		background: var(--color-lime);
		color: #000;
		border: none;
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 800;
		letter-spacing: 0.05em;
		padding: 10px;
		border-radius: 4px;
		cursor: pointer;
		transition: all 0.15s ease;
		margin-top: 0.25rem;
	}

	.dispatch-render-btn:hover:not(:disabled) {
		background: #bce600;
		box-shadow: 0 0 16px rgba(212, 255, 0, 0.4);
		transform: translateY(-1px);
	}

	.dispatch-render-btn:disabled {
		opacity: 0.5;
		cursor: not-allowed;
	}
</style>
