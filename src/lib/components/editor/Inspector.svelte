<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import type { AspectRatioType, CaptionAnimationPreset } from '$lib/types/editor';
	import { 
		Crop, Type, Sliders, Volume2, Download, 
		Layers, Sparkles, Check, Flame, Palette, MoveVertical, ExternalLink
	} from 'lucide-svelte';
	import CaptionInspectorPanel from '$lib/components/captions/CaptionInspectorPanel.svelte';

	interface Props {
		onTriggerExport: () => void;
	}

	let { onTriggerExport }: Props = $props();

	let selectedSegment = $derived(
		editor.captionSegments.find(s => s.id === editor.selectedSegmentId) || editor.captionSegments[0]
	);
</script>

<aside class="inspector-panel" aria-label="Contextual Inspector" data-tour="inspector">
	<!-- Tab Bar -->
	<div class="inspector-tabs-header" role="tablist">
		<button
			type="button"
			class="tab-btn"
			class:active={editor.activeInspectorTab === 'framing'}
			onclick={() => (editor.activeInspectorTab = 'framing')}
			role="tab"
			aria-selected={editor.activeInspectorTab === 'framing'}
		>
			<Crop size={13} />
			<span>FRAMING</span>
		</button>

		<button
			type="button"
			class="tab-btn"
			class:active={editor.activeInspectorTab === 'captions'}
			onclick={() => (editor.activeInspectorTab = 'captions')}
			role="tab"
			aria-selected={editor.activeInspectorTab === 'captions'}
		>
			<Type size={13} />
			<span>CAPTIONS</span>
		</button>

		<button
			type="button"
			class="tab-btn"
			class:active={editor.activeInspectorTab === 'audio'}
			onclick={() => (editor.activeInspectorTab = 'audio')}
			role="tab"
			aria-selected={editor.activeInspectorTab === 'audio'}
		>
			<Volume2 size={13} />
			<span>AUDIO</span>
		</button>

		<button
			type="button"
			class="tab-btn"
			class:active={editor.activeInspectorTab === 'export'}
			onclick={() => (editor.activeInspectorTab = 'export')}
			role="tab"
			aria-selected={editor.activeInspectorTab === 'export'}
		>
			<Download size={13} />
			<span>EXPORT</span>
		</button>
	</div>

	<!-- Tab 1: Framing & Crop -->
	{#if editor.activeInspectorTab === 'framing'}
		<div class="inspector-content">
			<div class="section-group">
				<span class="group-title">Social Aspect Ratio</span>
				<div class="aspect-grid">
					{#each (['9:16', '16:9', '1:1', '4:5'] as AspectRatioType[]) as ratio}
						<button
							type="button"
							class="ratio-card"
							class:active={editor.framing.aspectRatio === ratio}
							onclick={() => editor.setAspect(ratio)}
						>
							<span class="ratio-val">{ratio}</span>
							<span class="ratio-desc">
								{#if ratio === '9:16'}Shorts / Reels
								{:else if ratio === '16:9'}Cinema Master
								{:else if ratio === '1:1'}Square Feed
								{:else}Social Portrait{/if}
							</span>
						</button>
					{/each}
				</div>
			</div>

			<div class="section-group">
				<div class="label-row">
					<span class="group-title">Speaker Framing (Horizontal Pan)</span>
					<span class="value-readout">{editor.framing.panX > 0 ? '+' : ''}{editor.framing.panX.toFixed(1)}%</span>
				</div>
				<div class="slider-row">
					<input
						type="range"
						min="-50"
						max="50"
						step="0.5"
						bind:value={editor.framing.panX}
						class="tech-range"
						aria-label="Camera Pan X Offset"
					/>
					<button
						type="button"
						class="mini-action-btn"
						onclick={() => (editor.framing.panX = 0)}
						title="Reset to Center"
					>
						RESET
					</button>
				</div>
			</div>

			<div class="section-group">
				<div class="label-row">
					<span class="group-title">Vertical Framing (Tilt / Pan Y)</span>
					<span class="value-readout">{editor.framing.panY > 0 ? '+' : ''}{editor.framing.panY.toFixed(1)}%</span>
				</div>
				<div class="slider-row">
					<input
						type="range"
						min="-50"
						max="50"
						step="0.5"
						bind:value={editor.framing.panY}
						class="tech-range"
						aria-label="Camera Pan Y Offset"
					/>
					<button
						type="button"
						class="mini-action-btn"
						onclick={() => (editor.framing.panY = 0)}
						title="Reset to Center"
					>
						RESET
					</button>
				</div>
			</div>

			<div class="section-group">
				<div class="label-row">
					<span class="group-title">Zoom / Punch-In Scale</span>
					<span class="value-readout">{editor.framing.scale.toFixed(2)}x</span>
				</div>
				<div class="slider-row">
					<input
						type="range"
						min="1.0"
						max="3.0"
						step="0.05"
						bind:value={editor.framing.scale}
						class="tech-range"
						aria-label="Punch-In Scale"
					/>
					<button
						type="button"
						class="mini-action-btn"
						onclick={() => (editor.framing.scale = 1.0)}
						title="Reset to 1.0x"
					>
						1.0x
					</button>
				</div>
			</div>

			<div class="section-group">
				<span class="group-title">Guides & Smart Framing</span>
				<label class="toggle-control-row">
					<span>Platform Safe Margin Guides</span>
					<input
						type="checkbox"
						bind:checked={editor.framing.safeZoneOverlay}
						class="tech-checkbox"
					/>
				</label>
				<label class="toggle-control-row">
					<span>Auto-Center Active Speaker</span>
					<input
						type="checkbox"
						bind:checked={editor.framing.autoTrackSpeaker}
						class="tech-checkbox"
					/>
				</label>
			</div>
		</div>

	<!-- Tab 2: Captions & Typography -->
	{:else if editor.activeInspectorTab === 'captions'}
		<div class="inspector-content">
			<!-- Link to Dedicated Caption Studio -->
			<a href="/captions" class="open-caption-studio-pill">
				<Sparkles size={14} />
				<span>Launch Full Caption Studio</span>
				<ExternalLink size={12} />
			</a>

			<!-- Editable active segment text -->
			{#if selectedSegment}
				<div class="section-group">
					<span class="group-title">Edit Active Subtitle Segment</span>
					<textarea
						bind:value={selectedSegment.text}
						class="caption-edit-textarea"
						rows="2"
						aria-label="Caption Text"
					></textarea>
					<div class="segment-timing-meta">
						<span>START: {selectedSegment.start.toFixed(2)}s</span>
						<span>END: {selectedSegment.end.toFixed(2)}s</span>
					</div>
				</div>
			{/if}

			<!-- Unified Caption Controls Inspector -->
			<CaptionInspectorPanel />
		</div>

	<!-- Tab 3: Audio Cadence -->
	{:else if editor.activeInspectorTab === 'audio'}
		<div class="inspector-content">
			<div class="section-group">
				<div class="label-row">
					<span class="group-title">Master Audio Volume</span>
					<span class="value-readout">{Math.round(editor.volume * 100)}%</span>
				</div>
				<input
					type="range"
					min="0"
					max="1"
					step="0.05"
					bind:value={editor.volume}
					class="tech-range"
					aria-label="Master Volume"
				/>
			</div>

			<div class="section-group">
				<span class="group-title">Audio Waveform Status</span>
				<div class="audio-status-card">
					<span class="status-label">STATUS:</span>
					<span class="status-val accent">
						{#if editor.currentClip?.waveformState === 'ready'}
							PCM BUFFER DECODED (REAL PEAKS)
						{:else if editor.currentClip?.waveformState === 'extracting'}
							DECODING VIA WEB AUDIO API...
						{:else if editor.currentClip?.waveformState === 'unavailable'}
							NO AUDIO STREAM DETECTED
						{:else}
							READY
						{/if}
					</span>
				</div>
			</div>

			<div class="section-group">
				<span class="group-title">AI Voice Enhancement</span>
				<label class="toggle-control-row">
					<span>Auto Silence Reduction</span>
					<input type="checkbox" checked class="tech-checkbox" />
				</label>
				<label class="toggle-control-row">
					<span>Vocal Clarity Equalizer</span>
					<input type="checkbox" checked class="tech-checkbox" />
				</label>
			</div>
		</div>

	<!-- Tab 4: Export Settings -->
	{:else}
		<div class="inspector-content">
			<div class="section-group">
				<span class="group-title">Export Profile Summary</span>
				<div class="export-summary-box">
					<div class="summary-row">
						<span>Aspect:</span>
						<strong>{editor.framing.aspectRatio} Vertical</strong>
					</div>
					<div class="summary-row">
						<span>Resolution:</span>
						<strong>{editor.exportSettings.resolution}</strong>
					</div>
					<div class="summary-row">
						<span>Frame Rate:</span>
						<strong>{editor.exportSettings.fps} FPS Locked</strong>
					</div>
					<div class="summary-row">
						<span>Encoding Engine:</span>
						<strong class="lime-text">Hardware GPU (H.265)</strong>
					</div>
				</div>
			</div>

			<div class="section-group">
				<span class="group-title">Video Container Format</span>
				<select
					bind:value={editor.exportSettings.format}
					class="tech-select"
					aria-label="Export Format"
				>
					<option value="mp4">MP4 (H.265 / HEVC - Universal)</option>
					<option value="webm">WebM (VP9 - Open Web)</option>
					<option value="prores">Apple ProRes 422 (Studio Master)</option>
				</select>
			</div>

			<div class="section-group">
				<label class="toggle-control-row">
					<span>Burn-in Vector Captions</span>
					<input
						type="checkbox"
						bind:checked={editor.exportSettings.burnCaptions}
						class="tech-checkbox"
					/>
				</label>
			</div>

			<button
				type="button"
				class="btn-primary export-trigger-btn"
				onclick={onTriggerExport}
			>
				<Download size={16} />
				<span>Dispatch Cloud Render</span>
			</button>
		</div>
	{/if}
</aside>

<style>
	.open-caption-studio-pill {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.45rem;
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 800;
		text-decoration: none;
		padding: 7px 10px;
		border-radius: var(--radius-xs);
		margin-bottom: 0.35rem;
		transition: all 0.15s ease;
		letter-spacing: 0.04em;
	}

	.open-caption-studio-pill:hover {
		background: var(--color-lime);
		color: #000;
		box-shadow: 0 0 12px rgba(212, 255, 0, 0.3);
	}

	.inspector-panel {
		width: 300px;
		background: #09090d;
		border-left: 1px solid var(--border-medium);
		display: flex;
		flex-direction: column;
		user-select: none;
		z-index: 10;
		overflow-y: auto;
	}

	@media (max-width: 1080px) {
		.open-caption-studio-pill {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.45rem;
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 800;
		text-decoration: none;
		padding: 7px 10px;
		border-radius: var(--radius-xs);
		margin-bottom: 0.35rem;
		transition: all 0.15s ease;
		letter-spacing: 0.04em;
	}

	.open-caption-studio-pill:hover {
		background: var(--color-lime);
		color: #000;
		box-shadow: 0 0 12px rgba(212, 255, 0, 0.3);
	}

	.inspector-panel {
			width: 260px;
		}
	}

	/* Tabs Header */
	.inspector-tabs-header {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		height: 38px;
		background: #0d0d14;
		border-bottom: 1px solid var(--border-subtle);
	}

	.tab-btn {
		background: transparent;
		border: none;
		border-bottom: 2px solid transparent;
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 600;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 2px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.tab-btn:hover {
		color: var(--text-primary);
		background: rgba(255, 255, 255, 0.02);
	}

	.tab-btn.active {
		color: var(--color-lime);
		border-bottom-color: var(--color-lime);
		background: var(--color-lime-dim);
	}

	/* Inspector Content */
	.inspector-content {
		padding: 1rem;
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
	}

	.section-group {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.group-title {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-muted);
		letter-spacing: 0.06em;
	}

	.label-row {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
	}

	.value-readout {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--color-lime);
		font-weight: 700;
	}

	/* Aspect Ratio Grid */
	.aspect-grid {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.4rem;
	}

	.ratio-card {
		background: #111118;
		border: 1px solid var(--border-subtle);
		padding: 0.6rem 0.5rem;
		border-radius: var(--radius-xs);
		cursor: pointer;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 2px;
		transition: all 0.15s ease;
	}

	.ratio-card:hover {
		border-color: var(--border-medium);
	}

	.ratio-card.active {
		border-color: var(--color-lime);
		background: var(--color-lime-dim);
	}

	.ratio-val {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 700;
		color: var(--text-primary);
	}

	.ratio-card.active .ratio-val {
		color: var(--color-lime);
	}

	.ratio-desc {
		font-size: 0.5625rem;
		color: var(--text-dim);
	}

	/* Slider Controls */
	.slider-row {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.tech-range {
		flex: 1;
		height: 3px;
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	.mini-action-btn {
		background: #151520;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5rem;
		padding: 2px 6px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	.mini-action-btn:hover {
		color: var(--text-primary);
		border-color: var(--border-medium);
	}

	.toggle-control-row {
		display: flex;
		justify-content: space-between;
		align-items: center;
		font-size: 0.75rem;
		color: var(--text-secondary);
		cursor: pointer;
		padding: 4px 0;
	}

	.tech-checkbox {
		accent-color: var(--color-lime);
		width: 14px;
		height: 14px;
		cursor: pointer;
	}

	/* Caption Edit Textarea */
	.caption-edit-textarea {
		width: 100%;
		background: #050508;
		border: 1px solid var(--border-subtle);
		color: var(--text-primary);
		font-family: var(--font-sans);
		font-size: 0.75rem;
		padding: 0.5rem;
		border-radius: var(--radius-xs);
		resize: vertical;
	}

	.caption-edit-textarea:focus {
		outline: none;
		border-color: var(--color-lime);
	}

	.segment-timing-meta {
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
	}

	.tech-select {
		width: 100%;
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-primary);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		padding: 0.45rem;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	/* Audio & Export summaries */
	.audio-status-card, .export-summary-box {
		background: #050508;
		border: 1px solid var(--border-subtle);
		padding: 0.65rem;
		border-radius: var(--radius-xs);
		font-family: var(--font-mono);
		font-size: 0.625rem;
	}

	.summary-row {
		display: flex;
		justify-content: space-between;
		color: var(--text-muted);
		padding: 2px 0;
	}

	.summary-row strong {
		color: var(--text-primary);
	}

	.lime-text {
		color: var(--color-lime) !important;
	}

	.export-trigger-btn {
		width: 100%;
		font-size: 0.875rem;
		padding: 0.75rem;
		margin-top: 0.5rem;
	}
</style>
