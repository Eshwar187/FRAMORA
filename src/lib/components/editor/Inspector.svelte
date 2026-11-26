<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { ingest } from '$lib/stores/ingestStore.svelte';
	import type { AspectRatioType, CaptionAnimationPreset } from '$lib/types/editor';
	import { formatDuration } from '$lib/utils/audioWaveform';
	import { 
		Crop, Type, Sliders, Volume2, Download, 
		Layers, Sparkles, Check, Flame, Palette, MoveVertical, ExternalLink,
		Scissors, Trash2, Film, Clock, X
	} from 'lucide-svelte';
	import CaptionInspectorPanel from '$lib/components/captions/CaptionInspectorPanel.svelte';

	interface Props {
		onTriggerExport: () => void;
	}

	let { onTriggerExport }: Props = $props();

	let activeClip = $derived(editor.selectedClip);

	let canSplitActiveClip = $derived.by(() => {
		if (!activeClip) return false;
		return editor.currentTime > activeClip.timelineStart + 0.15 && editor.currentTime < activeClip.timelineEnd - 0.15;
	});

	let selectedSegment = $derived(
		editor.captionSegments.find(s => s.id === editor.selectedSegmentId) || editor.captionSegments[0]
	);

	let captionSearchQuery = $state('');
	let filteredCaptionSegments = $derived.by(() => {
		const q = captionSearchQuery.trim().toLowerCase();
		if (!q) return editor.captionSegments;
		return editor.captionSegments.filter((s) => s.text.toLowerCase().includes(q));
	});

	function selectRelativeSegment(delta: number) {
		if (editor.captionSegments.length === 0) return;
		const idx = editor.captionSegments.findIndex((s) => s.id === selectedSegment?.id);
		const nextIdx = Math.max(0, Math.min(editor.captionSegments.length - 1, (idx === -1 ? 0 : idx) + delta));
		const next = editor.captionSegments[nextIdx];
		if (next) {
			editor.selectedSegmentId = next.id;
			editor.seek(next.start);
		}
	}
</script>

<aside class="inspector-panel" aria-label="Contextual Inspector" data-tour="inspector">
	<!-- Tab Bar -->
	<div class="inspector-tabs-header" role="tablist">
		<button
			type="button"
			class="tab-btn"
			class:active={editor.activeInspectorTab === 'clip'}
			onclick={() => (editor.activeInspectorTab = 'clip')}
			role="tab"
			aria-selected={editor.activeInspectorTab === 'clip'}
			title="Selected Clip Parameters"
		>
			<Sliders size={13} />
			<span>CLIP</span>
		</button>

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

	<!-- Tab 0: Context-Sensitive Clip Inspector -->
	{#if editor.activeInspectorTab === 'clip'}
		<div class="inspector-content">
			{#if activeClip}
				<!-- Clip Identity Group -->
				<div class="section-group">
					<div class="clip-header-badge-row">
						<span class="track-badge track-{activeClip.trackId}">
							{activeClip.trackId === 'v1' ? 'V1 VIDEO' : activeClip.trackId === 'a1' ? 'A1 AUDIO' : 'CC CAPTION'}
						</span>
						<button
							type="button"
							class="deselect-btn"
							onclick={() => editor.selectClip(null)}
							title="Deselect Clip"
						>
							<X size={12} />
							<span>Deselect</span>
						</button>
					</div>

					<div class="clip-title-display">
						<Film size={14} class="clip-type-icon" />
						<span class="clip-title-val">{activeClip.name}</span>
					</div>
				</div>

				<!-- Sequence Coordinates Group -->
				<div class="section-group">
					<span class="group-title">Timeline Coordinates</span>
					<div class="coords-grid">
						<div class="coord-card">
							<span class="coord-label">Start Time</span>
							<span class="coord-val">{formatDuration(activeClip.timelineStart)}</span>
						</div>
						<div class="coord-card">
							<span class="coord-label">End Time</span>
							<span class="coord-val">{formatDuration(activeClip.timelineEnd)}</span>
						</div>
						<div class="coord-card full-width">
							<span class="coord-label">Duration</span>
							<span class="coord-val highlight">{formatDuration(activeClip.timelineEnd - activeClip.timelineStart)}</span>
						</div>
					</div>
				</div>

				<!-- Source Media Range Group -->
				<div class="section-group">
					<span class="group-title">Source Media Range</span>
					<div class="coords-grid">
						<div class="coord-card">
							<span class="coord-label">Source In</span>
							<span class="coord-val">{formatDuration(activeClip.sourceStart)}</span>
						</div>
						<div class="coord-card">
							<span class="coord-label">Source Out</span>
							<span class="coord-val">{formatDuration(activeClip.sourceEnd)}</span>
						</div>
						<div class="coord-card full-width">
							<span class="coord-label">Source Master Total</span>
							<span class="coord-val">{formatDuration(activeClip.sourceDuration)}</span>
						</div>
					</div>
				</div>

				<!-- Audio Gain Volume (for Video and Audio Tracks) -->
				{#if activeClip.type === 'video' || activeClip.type === 'audio'}
					<div class="section-group">
						<div class="label-row">
							<span class="group-title">Audio Volume Gain</span>
							<span class="value-readout">{(activeClip.volumeDb || 0) > 0 ? '+' : ''}{(activeClip.volumeDb || 0).toFixed(1)} dB</span>
						</div>
						<div class="slider-row">
							<input
								type="range"
								min="-24"
								max="12"
								step="0.5"
								value={activeClip.volumeDb || 0}
								oninput={(e) => editor.updateClipProperties(activeClip!.id, { volumeDb: parseFloat((e.target as HTMLInputElement).value) })}
								class="tech-range"
								aria-label="Audio Volume Gain dB"
							/>
							<button
								type="button"
								class="mini-action-btn"
								onclick={() => editor.updateClipProperties(activeClip!.id, { volumeDb: 0 })}
								title="Reset to 0dB Unity Gain"
							>
								0 dB
							</button>
						</div>
					</div>
				{/if}

				<!-- Caption Text (for CC Tracks) -->
				{#if activeClip.trackId === 'cc' && activeClip.captionText}
					<div class="section-group">
						<span class="group-title">Caption Phrase</span>
						<div class="caption-phrase-box">
							<p class="caption-phrase-text">"{activeClip.captionText}"</p>
							{#if activeClip.words}
								<span class="caption-words-count">{activeClip.words.length} timed words</span>
							{/if}
						</div>
					</div>
				{/if}

				<!-- Clip Actions -->
				<div class="section-group">
					<span class="group-title">Clip Actions</span>
					<div class="clip-actions-row">
						<button
							type="button"
							class="clip-action-tool split-action"
							disabled={!canSplitActiveClip}
							onclick={() => editor.splitClip(activeClip!.id, editor.currentTime)}
							title={canSplitActiveClip ? 'Split clip at current playhead position (S)' : 'Playhead must be inside clip to split'}
						>
							<Scissors size={13} />
							<span>Split at Playhead</span>
						</button>
						<button
							type="button"
							class="clip-action-tool delete-action"
							onclick={() => editor.deleteClip(activeClip!.id)}
							title="Delete clip from sequence"
						>
							<Trash2 size={13} />
							<span>Delete Clip</span>
						</button>
					</div>
				</div>
			{:else}
				<!-- Empty Clip State -->
				<div class="empty-clip-inspector">
					<Film size={32} class="empty-inspector-icon" />
					<div class="empty-inspector-title">No Clip Selected</div>
					<p class="empty-inspector-desc">
						Click any clip on the V1 Video, A1 Audio, or CC Caption timeline tracks to inspect duration, source in/out points, and volume gain.
					</p>
				</div>
			{/if}
		</div>
	{/if}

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

			<!-- Editable active segment or honest empty/awaiting-ASR state -->
			{#if editor.captionSegments.length === 0}
				<div class="caption-empty-state" role="status">
					<Type size={22} class="empty-inspector-icon" />
					{#if ingest.jobState === 'awaiting_transcription'}
						<div class="empty-inspector-title">Awaiting FRAMORA ASR Model</div>
						<p class="empty-inspector-desc">
							Media &amp; audio extraction completed. Captions will appear here once transcription is resumed with FRAMORA's speech model.
						</p>
					{:else}
						<div class="empty-inspector-title">No Captions Available</div>
						<p class="empty-inspector-desc">
							This timeline has no transcribed caption segments yet. Upload and transcribe media in Ingest to generate timed captions.
						</p>
					{/if}
					<a href="/ingest" class="open-caption-studio-pill">Open Media Ingest</a>
				</div>
			{:else if selectedSegment}
				<div class="section-group">
					<div class="label-row">
						<span class="group-title">Caption Segments ({editor.captionSegments.length})</span>
						<div style="display:flex; gap:4px; align-items:center;">
							<button
								type="button"
								class="mini-action-btn"
								onclick={() => editor.addCaptionSegment()}
								title="Add caption segment at playhead"
							>+ ADD</button>
							<button
								type="button"
								class="mini-action-btn danger"
								onclick={() => editor.deleteCaptionSegment(selectedSegment.id)}
								title="Delete selected caption segment"
							>
								<Trash2 size={11} />
								<span>DEL</span>
							</button>
						</div>
					</div>

					<div style="display:flex; gap:4px; align-items:center; justify-content:space-between; font-size:0.65rem; font-family:var(--font-mono); color:var(--text-secondary);">
						<span>STATE: {editor.captionStatus.toUpperCase()}</span>
						<button
							type="button"
							class="mini-action-btn"
							onclick={() => editor.generateCaptionsFromBackend()}
							disabled={editor.captionStatus === 'transcribing'}
						>
							{editor.captionStatus === 'transcribing' ? 'TRANSCRIBING...' : 'AUTO-TRANSCRIBE'}
						</button>
					</div>

					{#if editor.captionError}
						<div style="font-size:0.68rem; color:#ffd166; background:rgba(255,193,7,0.1); border:1px solid rgba(255,193,7,0.3); padding:4px 6px; border-radius:4px;">
							{editor.captionError}
						</div>
					{/if}

					<input
						type="search"
						bind:value={captionSearchQuery}
						placeholder="Search transcript text..."
						class="caption-seg-select"
						aria-label="Search transcript text"
					/>

					<select
						class="caption-seg-select"
						value={selectedSegment.id}
						onchange={(e) => {
							const id = (e.currentTarget as HTMLSelectElement).value;
							editor.selectedSegmentId = id;
							const found = editor.captionSegments.find((s) => s.id === id);
							if (found) editor.seek(found.start);
						}}
						aria-label="Select caption segment"
					>
						{#each filteredCaptionSegments as seg, i}
							<option value={seg.id}>
								#{i + 1} ({seg.start.toFixed(1)}s–{seg.end.toFixed(1)}s): {seg.text.slice(0, 36)}
							</option>
						{/each}
					</select>

					<div style="display:flex; gap:4px; flex-wrap:wrap;">
						<button type="button" class="mini-action-btn" onclick={() => selectRelativeSegment(-1)}>PREV</button>
						<button type="button" class="mini-action-btn" onclick={() => selectRelativeSegment(1)}>NEXT</button>
						<button type="button" class="mini-action-btn" onclick={() => editor.splitCaptionSegment(selectedSegment.id)}>SPLIT</button>
						<button type="button" class="mini-action-btn" onclick={() => editor.mergeCaptionSegments(selectedSegment.id)}>MERGE NEXT</button>
						<button type="button" class="mini-action-btn" onclick={() => editor.exportSubtitles('srt')} disabled={editor.isExportingSubtitles}>SRT</button>
						<button type="button" class="mini-action-btn" onclick={() => editor.exportSubtitles('vtt')} disabled={editor.isExportingSubtitles}>VTT</button>
						<button type="button" class="mini-action-btn" onclick={() => editor.exportSubtitles('ass')} disabled={editor.isExportingSubtitles}>ASS</button>
					</div>

					<textarea
						value={selectedSegment.text}
						oninput={(e) =>
							editor.updateCaptionSegment(selectedSegment.id, {
								text: (e.currentTarget as HTMLTextAreaElement).value
							})}
						class="caption-edit-textarea"
						rows="2"
						aria-label="Caption Text"
					></textarea>

					<div class="segment-timing-inputs">
						<label class="timing-field">
							<span>START (s)</span>
							<input
								type="number"
								step="0.1"
								min="0"
								value={Number(selectedSegment.start.toFixed(2))}
								onchange={(e) =>
									editor.updateCaptionSegment(selectedSegment.id, {
										start: parseFloat((e.currentTarget as HTMLInputElement).value) || 0
									})}
							/>
						</label>
						<label class="timing-field">
							<span>END (s)</span>
							<input
								type="number"
								step="0.1"
								min="0.2"
								value={Number(selectedSegment.end.toFixed(2))}
								onchange={(e) =>
									editor.updateCaptionSegment(selectedSegment.id, {
										end: parseFloat((e.currentTarget as HTMLInputElement).value) || selectedSegment.start + 0.5
									})}
							/>
						</label>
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

	.caption-empty-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		text-align: center;
		gap: 0.55rem;
		padding: 1rem 0.75rem;
		background: #0b0b10;
		border: 1px dashed var(--border-medium);
		border-radius: var(--radius-sm);
	}

	.caption-seg-select {
		width: 100%;
		background: #08080c;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		color: var(--text-primary);
		font-family: var(--font-mono);
		font-size: 0.72rem;
		padding: 0.4rem 0.5rem;
	}

	.segment-timing-inputs {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.5rem;
	}

	.timing-field {
		display: flex;
		flex-direction: column;
		gap: 0.2rem;
		font-family: var(--font-mono);
		font-size: 0.62rem;
		color: var(--text-secondary);
	}

	.timing-field input {
		width: 100%;
		background: #08080c;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		color: var(--text-primary);
		font-family: var(--font-mono);
		font-size: 0.74rem;
		padding: 0.3rem 0.45rem;
	}

	.mini-action-btn.danger {
		color: #ff6b81;
		border-color: rgba(255, 71, 87, 0.35);
		display: inline-flex;
		align-items: center;
		gap: 0.25rem;
	}

	.inspector-panel {
		width: clamp(268px, 21vw, 312px);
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

	.caption-empty-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		text-align: center;
		gap: 0.55rem;
		padding: 1rem 0.75rem;
		background: #0b0b10;
		border: 1px dashed var(--border-medium);
		border-radius: var(--radius-sm);
	}

	.caption-seg-select {
		width: 100%;
		background: #08080c;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		color: var(--text-primary);
		font-family: var(--font-mono);
		font-size: 0.72rem;
		padding: 0.4rem 0.5rem;
	}

	.segment-timing-inputs {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.5rem;
	}

	.timing-field {
		display: flex;
		flex-direction: column;
		gap: 0.2rem;
		font-family: var(--font-mono);
		font-size: 0.62rem;
		color: var(--text-secondary);
	}

	.timing-field input {
		width: 100%;
		background: #08080c;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		color: var(--text-primary);
		font-family: var(--font-mono);
		font-size: 0.74rem;
		padding: 0.3rem 0.45rem;
	}

	.mini-action-btn.danger {
		color: #ff6b81;
		border-color: rgba(255, 71, 87, 0.35);
		display: inline-flex;
		align-items: center;
		gap: 0.25rem;
	}

	.inspector-panel {
			width: 260px;
		}
	}

	/* Tabs Header */
	.inspector-tabs-header {
		display: grid;
		grid-template-columns: repeat(5, minmax(0, 1fr));
		height: 38px;
		flex-shrink: 0;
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

	/* Clip Inspector Styles */
	.clip-header-badge-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 8px;
	}

	.track-badge {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		padding: 2px 7px;
		border-radius: var(--radius-xs);
		letter-spacing: 0.05em;
	}

	.track-badge.track-v1 {
		background: rgba(59, 130, 246, 0.15);
		border: 1px solid rgba(59, 130, 246, 0.4);
		color: #60a5fa;
	}

	.track-badge.track-a1 {
		background: rgba(34, 197, 94, 0.15);
		border: 1px solid rgba(34, 197, 94, 0.4);
		color: #4ade80;
	}

	.track-badge.track-cc {
		background: rgba(212, 255, 0, 0.12);
		border: 1px solid rgba(212, 255, 0, 0.35);
		color: var(--color-lime);
	}

	.deselect-btn {
		display: inline-flex;
		align-items: center;
		gap: 3px;
		background: transparent;
		border: none;
		color: var(--text-dim);
		font-family: var(--font-sans);
		font-size: 0.7rem;
		cursor: pointer;
		padding: 2px 4px;
	}

	.deselect-btn:hover {
		color: var(--text-primary);
	}

	.clip-title-display {
		display: flex;
		align-items: center;
		gap: 8px;
		background: #0b0b10;
		border: 1px solid var(--border-subtle);
		padding: 8px 10px;
		border-radius: var(--radius-xs);
	}

	:global(.clip-type-icon) {
		color: var(--color-lime);
		flex-shrink: 0;
	}

	.clip-title-val {
		font-size: 0.8125rem;
		font-weight: 600;
		color: var(--text-primary);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.coords-grid {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 6px;
	}

	.coord-card {
		background: #09090f;
		border: 1px solid var(--border-subtle);
		padding: 6px 8px;
		border-radius: var(--radius-xs);
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.coord-card.full-width {
		grid-column: span 2;
	}

	.coord-label {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.coord-val {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--text-primary);
	}

	.coord-val.highlight {
		color: var(--color-lime);
		font-weight: 700;
	}

	.caption-phrase-box {
		background: #09090f;
		border: 1px solid var(--border-subtle);
		padding: 8px 10px;
		border-radius: var(--radius-xs);
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.caption-phrase-text {
		font-size: 0.8125rem;
		color: var(--text-primary);
		font-style: italic;
		line-height: 1.4;
		margin: 0;
	}

	.caption-words-count {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--color-lime);
	}

	.clip-actions-row {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.clip-action-tool {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 6px;
		padding: 7px 10px;
		border-radius: var(--radius-xs);
		font-family: var(--font-sans);
		font-size: 0.75rem;
		font-weight: 600;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.clip-action-tool.split-action {
		background: rgba(255, 255, 255, 0.04);
		border: 1px solid var(--border-subtle);
		color: var(--text-primary);
	}

	.clip-action-tool.split-action:hover:not(:disabled) {
		background: rgba(255, 255, 255, 0.08);
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	.clip-action-tool.split-action:disabled {
		opacity: 0.4;
		cursor: not-allowed;
	}

	.clip-action-tool.delete-action {
		background: rgba(239, 68, 68, 0.08);
		border: 1px solid rgba(239, 68, 68, 0.25);
		color: #f87171;
	}

	.clip-action-tool.delete-action:hover {
		background: rgba(239, 68, 68, 0.16);
		border-color: #ef4444;
	}

	.empty-clip-inspector {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		text-align: center;
		padding: 36px 16px;
		gap: 12px;
	}

	:global(.empty-inspector-icon) {
		color: var(--text-dim);
	}

	.empty-inspector-title {
		font-size: 0.875rem;
		font-weight: 700;
		color: var(--text-primary);
	}

	.empty-inspector-desc {
		font-size: 0.75rem;
		color: var(--text-dim);
		line-height: 1.5;
		margin: 0;
	}
</style>
