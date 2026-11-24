<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { 
		Sparkles, X, Volume2, Shield, Sliders, Type, CheckCircle, 
		AlertTriangle, XCircle, RotateCcw, ArrowRight, Gauge, 
		Layers, Music, Download, Check, RefreshCw, Wand2, Info
	} from 'lucide-svelte';

	interface Props {
		isOpen: boolean;
		onClose: () => void;
	}

	let { isOpen, onClose }: Props = $props();

	// Local configuration for Dialogue Enhancer
	let denoiseEnabled = $state(true);
	let denoiseStrength = $state(10.0);
	let dehumEnabled = $state(false);
	let dehumFreq = $state(60);
	let highpassEnabled = $state(true);
	let lowpassEnabled = $state(true);
	let clarityEqEnabled = $state(true);
	let clarityBoost = $state(2.5);
	let compressorEnabled = $state(true);
	let limiterEnabled = $state(true);
	let loudnessNormEnabled = $state(true);
	let targetLufs = $state(-14.0);

	// Local configuration for Ducking
	let duckingEnabled = $state(true);
	let duckingDepth = $state(-14.0);
	let duckingThreshold = $state(-22.0);
	let attackMs = $state(120);
	let releaseMs = $state(600);
	let fadeInSec = $state(1.2);
	let fadeOutSec = $state(1.8);

	// Local configuration for Captions & QA
	let captionPreset = $state('word-highlight');
	let maxWordsPerGroup = $state(4);
	let qaPlatform = $state('youtube');

	function handlePlatformChange(e: Event) {
		const target = e.target as HTMLSelectElement;
		qaPlatform = target.value;
		if (editor.finishingActiveTab === 'audio') {
			editor.runAudioDiagnosis(qaPlatform);
		} else if (editor.finishingActiveTab === 'qa') {
			editor.runExportQaCheck(qaPlatform);
		}
	}

	function handleApplyEnhance() {
		editor.applyDialogueEnhancement({
			denoise_enabled: denoiseEnabled,
			denoise_strength_db: denoiseStrength,
			dehum_enabled: dehumEnabled,
			dehum_frequency_hz: dehumFreq,
			highpass_enabled: highpassEnabled,
			lowpass_enabled: lowpassEnabled,
			clarity_eq_enabled: clarityEqEnabled,
			clarity_boost_db: clarityBoost,
			compressor_enabled: compressorEnabled,
			limiter_enabled: limiterEnabled,
			loudness_norm_enabled: loudnessNormEnabled,
			target_lufs: targetLufs
		});
	}

	function handleApplyDucking() {
		editor.applyMusicDucking({
			ducking_enabled: duckingEnabled,
			ducking_depth_db: duckingDepth,
			ducking_threshold_db: duckingThreshold,
			attack_ms: attackMs,
			release_ms: releaseMs,
			fade_in_sec: fadeInSec,
			fade_out_sec: fadeOutSec,
			peak_protection: true
		});
	}
</script>

{#if isOpen}
	<div
		class="modal-backdrop"
		onclick={onClose}
		role="dialog"
		aria-modal="true"
		tabindex="-1"
		onkeydown={(e) => e.key === 'Escape' && onClose()}
	>
		<div class="modal-dialog" onclick={(e) => e.stopPropagation()} role="presentation">
			<!-- Header -->
			<div class="dialog-header">
				<div class="header-tag">
					<Sparkles size={14} class="tag-icon" />
					<span class="mono-label">PROFESSIONAL FINISHING & AUDIO SUITE (PHASE 2J.5)</span>
				</div>
				<button type="button" class="close-icon-btn" onclick={onClose} aria-label="Close dialog">
					<X size={15} />
				</button>
			</div>

			<!-- Tab Navigation -->
			<nav class="finishing-tabs">
				<button
					type="button"
					class="tab-btn"
					class:active={editor.finishingActiveTab === 'audio'}
					onclick={() => editor.openFinishingModal('audio')}
				>
					<Volume2 size={14} />
					<span>Audio Health & LUFS</span>
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={editor.finishingActiveTab === 'dialogue'}
					onclick={() => editor.openFinishingModal('dialogue')}
				>
					<Sliders size={14} />
					<span>Dialogue Polish</span>
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={editor.finishingActiveTab === 'ducking'}
					onclick={() => editor.openFinishingModal('ducking')}
				>
					<Music size={14} />
					<span>Music Ducking</span>
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={editor.finishingActiveTab === 'captions'}
					onclick={() => editor.openFinishingModal('captions')}
				>
					<Type size={14} />
					<span>Captions & QA</span>
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={editor.finishingActiveTab === 'qa'}
					onclick={() => editor.openFinishingModal('qa')}
				>
					<Shield size={14} />
					<span>Export QA Checklist</span>
				</button>
			</nav>

			<!-- Body -->
			<div class="dialog-body">
				<!-- TAB 1: AUDIO HEALTH & LUFS -->
				{#if editor.finishingActiveTab === 'audio'}
					<div class="tab-pane">
						<div class="pane-header-row">
							<div>
								<h3 class="pane-title">Acoustic Quality & EBU R128 Loudness</h3>
								<p class="pane-desc">Calculates genuine ITU-R BS.1770 integrated loudness, true-peak ceiling, and dynamic range.</p>
							</div>
							<div class="pane-controls">
								<select class="select-input" value={qaPlatform} onchange={handlePlatformChange}>
									<option value="youtube">YouTube / Spotify (-14 LUFS)</option>
									<option value="apple_podcasts">Apple Podcasts (-16 LUFS)</option>
									<option value="broadcast_ebu">Broadcast EBU R128 (-23 LUFS)</option>
									<option value="tiktok">TikTok / Reels (-14 LUFS)</option>
								</select>
								<button
									type="button"
									class="btn-secondary"
									onclick={() => editor.runAudioDiagnosis(qaPlatform)}
									disabled={editor.isDiagnosingAudio}
								>
									<RefreshCw size={13} class={editor.isDiagnosingAudio ? 'spinning' : ''} />
									<span>{editor.isDiagnosingAudio ? 'Analyzing...' : 'Re-Scan Audio'}</span>
								</button>
							</div>
						</div>

						{#if editor.audioHealthReport}
							{@const rep = editor.audioHealthReport}
							<div class="health-summary-banner" class:banner-pass={rep.compliance_pass} class:banner-warn={!rep.compliance_pass}>
								<div class="banner-status-badge">
									{#if rep.compliance_pass}
										<CheckCircle size={16} />
										<span>BROADCAST COMPLIANT</span>
									{:else}
										<AlertTriangle size={16} />
										<span>ATTENTION NEEDED</span>
									{/if}
								</div>
								<p class="banner-text">{rep.summary}</p>
							</div>

							<!-- Metrics Matrix -->
							<div class="metrics-grid">
								<div class="metric-card">
									<span class="m-label">INTEGRATED LOUDNESS</span>
									<span class="m-val highlight">{rep.measured_metrics.integrated_lufs} <small>LUFS</small></span>
									<span class="m-target">Target: {rep.target_lufs} LUFS (±1.5)</span>
								</div>

								<div class="metric-card">
									<span class="m-label">TRUE PEAK</span>
									<span class="m-val" class:error={rep.measured_metrics.true_peak_dbtp > rep.max_true_peak_dbtp}>
										{rep.measured_metrics.true_peak_dbtp} <small>dBTP</small>
									</span>
									<span class="m-target">Ceiling: {rep.max_true_peak_dbtp} dBTP</span>
								</div>

								<div class="metric-card">
									<span class="m-label">LOUDNESS RANGE</span>
									<span class="m-val">{rep.measured_metrics.loudness_range_lu} <small>LU</small></span>
									<span class="m-target">Cadence dynamic range</span>
								</div>

								<div class="metric-card">
									<span class="m-label">CLIPPING EVENTS</span>
									<span class="m-val" class:error={rep.measured_metrics.clipping_events_count > 0}>
										{rep.measured_metrics.clipping_events_count}
									</span>
									<span class="m-target">Samples &gt; -0.1 dBTP</span>
								</div>
							</div>

							<!-- Issues and Recommendations -->
							{#if rep.issues && rep.issues.length > 0}
								<div class="recommendations-box">
									<h4 class="rec-title">Acoustic Recommendations</h4>
									<ul class="rec-list">
										{#each rep.recommendations as rec}
											<li>{rec}</li>
										{/each}
									</ul>
								</div>
							{/if}
						{:else}
							<div class="loading-state">
								<RefreshCw size={24} class="spinning text-acid" />
								<p>Running high-precision EBU R128 acoustic analysis...</p>
							</div>
						{/if}
					</div>

				<!-- TAB 2: DIALOGUE ENHANCER -->
				{:else if editor.finishingActiveTab === 'dialogue'}
					<div class="tab-pane">
						<div class="pane-header-row">
							<div>
								<h3 class="pane-title">Non-Destructive Dialogue Enhancement</h3>
								<p class="pane-desc">Conservative speech restoration preserving 100% of master vocal timbre without robotic artifacts.</p>
							</div>
						</div>

						<div class="enhancer-grid">
							<!-- Filter 1: Rumble Highpass -->
							<label class="toggle-card">
								<div class="toggle-meta">
									<span class="toggle-title">Sub-bass Rumble Cut (High-pass 80 Hz)</span>
									<span class="toggle-sub">Eliminates microphone handling noise, desk thumps, and HVAC air rumble.</span>
								</div>
								<input type="checkbox" bind:checked={highpassEnabled} />
							</label>

							<!-- Filter 2: Mains Hum Notch -->
							<label class="toggle-card">
								<div class="toggle-meta">
									<span class="toggle-title">AC Mains Hum Removal (50/60 Hz Notch)</span>
									<span class="toggle-sub">Surgically removes electromagnetic power line buzzing.</span>
								</div>
								<input type="checkbox" bind:checked={dehumEnabled} />
							</label>

							<!-- Filter 3: Denoise -->
							<div class="slider-card">
								<div class="slider-header">
									<span class="toggle-title">Spectral Noise Reduction</span>
									<span class="slider-val">{denoiseStrength} dB</span>
								</div>
								<span class="toggle-sub">Conservative noise-floor suppression without phasing or hollow voices.</span>
								<input type="range" min="3" max="20" step="1" bind:value={denoiseStrength} />
							</div>

							<!-- Filter 4: Speech Presence EQ -->
							<div class="slider-card">
								<div class="slider-header">
									<span class="toggle-title">Speech Clarity Presence EQ (3 kHz)</span>
									<span class="slider-val">+{clarityBoost} dB</span>
								</div>
								<span class="toggle-sub">Brings dialogue forward in the mix for mobile phone speaker clarity.</span>
								<input type="range" min="0.5" max="5.0" step="0.5" bind:value={clarityBoost} />
							</div>

							<!-- Filter 5: Leveling Compressor -->
							<label class="toggle-card">
								<div class="toggle-meta">
									<span class="toggle-title">Vocal Leveling Compressor (3:1)</span>
									<span class="toggle-sub">Balances loud exclamations and quiet whispers for consistent listening.</span>
								</div>
								<input type="checkbox" bind:checked={compressorEnabled} />
							</label>

							<!-- Filter 6: True-Peak Limiter & Normalization -->
							<label class="toggle-card">
								<div class="toggle-meta">
									<span class="toggle-title">True-Peak Limiter & Loudness Normalization</span>
									<span class="toggle-sub">Protects inter-sample ceiling at -1.0 dBTP and normalizes to -14 LUFS.</span>
								</div>
								<input type="checkbox" bind:checked={loudnessNormEnabled} />
							</label>
						</div>

						<div class="action-footer">
							<button
								type="button"
								class="btn-primary"
								onclick={handleApplyEnhance}
								disabled={editor.isEnhancingDialogue}
							>
								<Wand2 size={14} class={editor.isEnhancingDialogue ? 'spinning' : ''} />
								<span>{editor.isEnhancingDialogue ? 'Rendering Polish...' : 'Apply Speech Enhancement'}</span>
							</button>

							{#if editor.dialogueEnhancementResult}
								<div class="feedback-badge success">
									<Check size={13} />
									<span>{editor.dialogueEnhancementResult.message}</span>
								</div>
							{/if}
						</div>
					</div>

				<!-- TAB 3: INTELLIGENT DUCKING -->
				{:else if editor.finishingActiveTab === 'ducking'}
					<div class="tab-pane">
						<div class="pane-header-row">
							<div>
								<h3 class="pane-title">Speech-Activated Background Music Ducking</h3>
								<p class="pane-desc">Automatically attenuates background music when dialogue speaks, smoothly restoring volume during pauses.</p>
							</div>
						</div>

						<div class="ducking-controls-grid">
							<div class="slider-card">
								<div class="slider-header">
									<span class="toggle-title">Ducking Attenuation Depth</span>
									<span class="slider-val">{duckingDepth} dB</span>
								</div>
								<span class="toggle-sub">How much background music is lowered when dialogue is active.</span>
								<input type="range" min="-24" max="-6" step="1" bind:value={duckingDepth} />
							</div>

							<div class="slider-card">
								<div class="slider-header">
									<span class="toggle-title">Speech Sensitivity Threshold</span>
									<span class="slider-val">{duckingThreshold} dB</span>
								</div>
								<span class="toggle-sub">Level of spoken voice required to activate music ducking.</span>
								<input type="range" min="-36" max="-12" step="1" bind:value={duckingThreshold} />
							</div>

							<div class="slider-card">
								<div class="slider-header">
									<span class="toggle-title">Attack Time (Fade Down)</span>
									<span class="slider-val">{attackMs} ms</span>
								</div>
								<span class="toggle-sub">Speed of music reduction when a speaker begins talking.</span>
								<input type="range" min="40" max="300" step="10" bind:value={attackMs} />
							</div>

							<div class="slider-card">
								<div class="slider-header">
									<span class="toggle-title">Release Time (Fade Up)</span>
									<span class="slider-val">{releaseMs} ms</span>
								</div>
								<span class="toggle-sub">Smooth recovery time for music after speaker finishes talking.</span>
								<input type="range" min="200" max="1500" step="50" bind:value={releaseMs} />
							</div>
						</div>

						<div class="action-footer">
							<button
								type="button"
								class="btn-primary"
								onclick={handleApplyDucking}
								disabled={editor.isCalculatingDucking}
							>
								<Music size={14} class={editor.isCalculatingDucking ? 'spinning' : ''} />
								<span>{editor.isCalculatingDucking ? 'Computing Envelope...' : 'Compute Ducking Automation'}</span>
							</button>

							{#if editor.musicDuckingResult}
								<div class="feedback-badge success">
									<Check size={13} />
									<span>{editor.musicDuckingResult.summary}</span>
								</div>
							{/if}
						</div>
					</div>

				<!-- TAB 4: CAPTION QUALITY AUDITOR -->
				{:else if editor.finishingActiveTab === 'captions'}
					<div class="tab-pane">
						<div class="pane-header-row">
							<div>
								<h3 class="pane-title">Caption Quality Assurance & Timing Validator</h3>
								<p class="pane-desc">Detects overlapping subtitles, rapid reading speeds, safe-zone overflow, and short display times.</p>
							</div>
							<div class="pane-controls">
								<button
									type="button"
									class="btn-primary"
									onclick={() => editor.autoFixCaptions()}
									disabled={editor.isAutoFixingCaptions}
								>
									<Wand2 size={13} />
									<span>{editor.isAutoFixingCaptions ? 'Fixing...' : 'Auto-Fix All Timing Overlaps'}</span>
								</button>
							</div>
						</div>

						{#if editor.captionValidationReport}
							{@const rep = editor.captionValidationReport}
							<div class="health-summary-banner" class:banner-pass={rep.passed_audit} class:banner-warn={!rep.passed_audit}>
								<div class="banner-status-badge">
									{#if rep.passed_audit}
										<CheckCircle size={16} />
										<span>CAPTIONS AUDIT PASSED</span>
									{:else}
										<AlertTriangle size={16} />
										<span>{rep.issues_count} ISSUES DETECTED</span>
									{/if}
								</div>
								<p class="banner-text">
									{rep.total_segments} caption groups • Avg Speed: {rep.average_cps} CPS • Peak Speed: {rep.max_cps} CPS
								</p>
							</div>

							<!-- Issues Checklist -->
							{#if rep.issues && rep.issues.length > 0}
								<div class="issues-list">
									{#each rep.issues as issue}
										<div class="issue-card" class:issue-error={issue.severity === 'error'} class:issue-warn={issue.severity === 'warning'}>
											<div class="issue-header">
												<span class="issue-code">{issue.code}</span>
												<span class="issue-time">{issue.start.toFixed(2)}s – {issue.end.toFixed(2)}s</span>
											</div>
											<p class="issue-desc">{issue.description}</p>
											<span class="issue-fix">Fix: {issue.suggested_fix}</span>
										</div>
									{/each}
								</div>
							{:else}
								<div class="empty-clean-state">
									<CheckCircle size={32} class="text-acid" />
									<p>All caption segments are perfectly synchronized with zero overlaps or reading speed issues.</p>
								</div>
							{/if}
						{:else}
							<div class="loading-state">
								<RefreshCw size={24} class="spinning text-acid" />
								<p>Validating caption timings and safe zones...</p>
							</div>
						{/if}
					</div>

				<!-- TAB 5: EXPORT QA CHECKLIST -->
				{:else if editor.finishingActiveTab === 'qa'}
					<div class="tab-pane">
						<div class="pane-header-row">
							<div>
								<h3 class="pane-title">Final Delivery & Export QA Verification</h3>
								<p class="pane-desc">Automated pre-flight technical inspection: black frames, frozen frames, clipping, sync, and platform readiness.</p>
							</div>
							<div class="pane-controls">
								<select class="select-input" value={qaPlatform} onchange={handlePlatformChange}>
									<option value="youtube">YouTube (1080x1920, -14 LUFS)</option>
									<option value="tiktok">TikTok / Reels (1080x1920, 60fps)</option>
									<option value="apple_podcasts">Apple Podcasts (-16 LUFS)</option>
									<option value="broadcast_ebu">Broadcast EBU R128 (-23 LUFS)</option>
								</select>
								<button
									type="button"
									class="btn-secondary"
									onclick={() => editor.runExportQaCheck(qaPlatform)}
									disabled={editor.isCheckingExportQa}
								>
									<RefreshCw size={13} class={editor.isCheckingExportQa ? 'spinning' : ''} />
									<span>{editor.isCheckingExportQa ? 'Verifying...' : 'Re-Run Audit'}</span>
								</button>
							</div>
						</div>

						{#if editor.exportQaReport}
							{@const rep = editor.exportQaReport}
							<!-- Readiness Score Bar -->
							<div class="readiness-card">
								<div class="readiness-header">
									<span class="readiness-label">MASTER EXPORT READINESS</span>
									<span class="readiness-pct">{rep.readiness_percentage}%</span>
								</div>
								<div class="readiness-track">
									<div class="readiness-fill" style="width: {rep.readiness_percentage}%;"></div>
								</div>
								<span class="readiness-sub">{rep.summary}</span>
							</div>

							<!-- Checklist Table -->
							<div class="qa-checks-table">
								{#each rep.checks as c}
									<div class="qa-row">
										<div class="qa-status-icon">
											{#if c.status === 'passed'}
												<CheckCircle size={15} class="text-acid" />
											{:else if c.status === 'warning'}
												<AlertTriangle size={15} class="text-amber-400" />
											{:else}
												<XCircle size={15} class="text-rose-500" />
											{/if}
										</div>
										<div class="qa-content">
											<div class="qa-title-row">
												<span class="qa-name">{c.check_name}</span>
												<span class="qa-val">{c.measured_value}</span>
											</div>
											<span class="qa-details">{c.details}</span>
											{#if c.remediation_hint}
												<span class="qa-remedy">Remedy: {c.remediation_hint}</span>
											{/if}
										</div>
									</div>
								{/each}
							</div>
						{:else}
							<div class="loading-state">
								<RefreshCw size={24} class="spinning text-acid" />
								<p>Running pre-flight quality verification...</p>
							</div>
						{/if}
					</div>
				{/if}
			</div>

			<!-- Footer -->
			<div class="dialog-footer">
				<button type="button" class="btn-secondary" onclick={onClose}>
					<span>Close Assistant</span>
				</button>
				<a href="/export" class="btn-primary">
					<Download size={14} />
					<span>Proceed to Master Export</span>
				</a>
			</div>
		</div>
	</div>
{/if}

<style>
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(8, 8, 12, 0.85);
		backdrop-filter: blur(8px);
		z-index: 9999;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 24px;
	}

	.modal-dialog {
		background: #0E0E14;
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 8px;
		width: 100%;
		max-width: 920px;
		max-height: 88vh;
		display: flex;
		flex-direction: column;
		box-shadow: 0 24px 64px rgba(0, 0, 0, 0.8);
		overflow: hidden;
		font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
	}

	.dialog-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 14px 20px;
		border-bottom: 1px solid rgba(255, 255, 255, 0.08);
		background: #12121A;
	}

	.header-tag {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	:global(.tag-icon) {
		color: #D4FF00;
	}

	.mono-label {
		font-size: 11px;
		font-weight: 700;
		letter-spacing: 0.08em;
		color: #EDEDED;
	}

	.close-icon-btn {
		background: transparent;
		border: none;
		color: #8E8E9F;
		cursor: pointer;
		padding: 4px;
		border-radius: 4px;
	}

	.close-icon-btn:hover {
		color: #FFFFFF;
		background: rgba(255, 255, 255, 0.06);
	}

	/* Tabs */
	.finishing-tabs {
		display: flex;
		background: #14141E;
		border-bottom: 1px solid rgba(255, 255, 255, 0.08);
		padding: 0 16px;
		gap: 4px;
		overflow-x: auto;
	}

	.tab-btn {
		background: transparent;
		border: none;
		color: #8E8E9F;
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 12px 14px;
		font-size: 12px;
		font-weight: 600;
		cursor: pointer;
		border-bottom: 2px solid transparent;
		transition: all 0.15s ease;
		white-space: nowrap;
	}

	.tab-btn:hover {
		color: #FFFFFF;
	}

	.tab-btn.active {
		color: #D4FF00;
		border-bottom-color: #D4FF00;
		background: rgba(212, 255, 0, 0.04);
	}

	/* Body */
	.dialog-body {
		flex: 1;
		overflow-y: auto;
		padding: 24px;
		background: #0E0E14;
	}

	.tab-pane {
		display: flex;
		flex-direction: column;
		gap: 20px;
	}

	.pane-header-row {
		display: flex;
		justify-content: space-between;
		align-items: flex-start;
		gap: 16px;
	}

	.pane-title {
		font-size: 15px;
		font-weight: 700;
		color: #FFFFFF;
		margin: 0 0 4px 0;
	}

	.pane-desc {
		font-size: 12px;
		color: #8E8E9F;
		margin: 0;
	}

	.pane-controls {
		display: flex;
		align-items: center;
		gap: 10px;
	}

	.select-input {
		background: #1B1B26;
		border: 1px solid rgba(255, 255, 255, 0.12);
		color: #FFFFFF;
		font-size: 12px;
		padding: 7px 12px;
		border-radius: 4px;
		outline: none;
	}

	/* Health Banner */
	.health-summary-banner {
		padding: 14px 16px;
		border-radius: 6px;
		display: flex;
		flex-direction: column;
		gap: 6px;
		border: 1px solid transparent;
	}

	.health-summary-banner.banner-pass {
		background: rgba(212, 255, 0, 0.06);
		border-color: rgba(212, 255, 0, 0.25);
	}

	.health-summary-banner.banner-warn {
		background: rgba(245, 158, 11, 0.08);
		border-color: rgba(245, 158, 11, 0.3);
	}

	.banner-status-badge {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 11px;
		font-weight: 800;
		letter-spacing: 0.06em;
	}

	.banner-pass .banner-status-badge {
		color: #D4FF00;
	}

	.banner-warn .banner-status-badge {
		color: #F59E0B;
	}

	.banner-text {
		font-size: 12px;
		color: #EDEDED;
		margin: 0;
	}

	/* Metrics Grid */
	.metrics-grid {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: 12px;
	}

	.metric-card {
		background: #14141E;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		padding: 14px;
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.m-label {
		font-size: 10px;
		font-weight: 700;
		color: #8E8E9F;
		letter-spacing: 0.05em;
	}

	.m-val {
		font-size: 20px;
		font-weight: 800;
		color: #FFFFFF;
	}

	.m-val.highlight {
		color: #D4FF00;
	}

	.m-val.error {
		color: #F43F5E;
	}

	.m-val small {
		font-size: 12px;
		font-weight: 500;
		color: #8E8E9F;
	}

	.m-target {
		font-size: 11px;
		color: #6C6C7E;
	}

	/* Recommendations */
	.recommendations-box {
		background: #14141E;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		padding: 16px;
	}

	.rec-title {
		font-size: 12px;
		font-weight: 700;
		color: #FFFFFF;
		margin: 0 0 10px 0;
	}

	.rec-list {
		margin: 0;
		padding-left: 18px;
		font-size: 12px;
		color: #8E8E9F;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	/* Enhancer & Ducking Grid */
	.enhancer-grid, .ducking-controls-grid {
		display: grid;
		grid-template-columns: repeat(2, 1fr);
		gap: 12px;
	}

	.toggle-card, .slider-card {
		background: #14141E;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		padding: 14px;
		display: flex;
	}

	.toggle-card {
		align-items: center;
		justify-content: space-between;
		cursor: pointer;
	}

	.slider-card {
		flex-direction: column;
		gap: 6px;
	}

	.slider-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.slider-val {
		font-size: 12px;
		font-weight: 700;
		color: #D4FF00;
	}

	.toggle-meta {
		display: flex;
		flex-direction: column;
		gap: 2px;
		max-width: 85%;
	}

	.toggle-title {
		font-size: 12px;
		font-weight: 700;
		color: #FFFFFF;
	}

	.toggle-sub {
		font-size: 11px;
		color: #8E8E9F;
	}

	input[type="range"] {
		accent-color: #D4FF00;
		width: 100%;
		margin-top: 6px;
	}

	input[type="checkbox"] {
		accent-color: #D4FF00;
		width: 16px;
		height: 16px;
		cursor: pointer;
	}

	/* Action Footer */
	.action-footer {
		display: flex;
		align-items: center;
		gap: 16px;
		padding-top: 8px;
	}

	.feedback-badge {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 12px;
		padding: 6px 12px;
		border-radius: 4px;
	}

	.feedback-badge.success {
		background: rgba(212, 255, 0, 0.1);
		color: #D4FF00;
	}

	/* Captions Issues */
	.issues-list {
		display: flex;
		flex-direction: column;
		gap: 10px;
	}

	.issue-card {
		background: #14141E;
		border-radius: 6px;
		padding: 12px 14px;
		border-left: 3px solid #8E8E9F;
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.issue-card.issue-error {
		border-left-color: #F43F5E;
	}

	.issue-card.issue-warn {
		border-left-color: #F59E0B;
	}

	.issue-header {
		display: flex;
		justify-content: space-between;
		font-size: 11px;
		font-weight: 700;
	}

	.issue-code {
		color: #EDEDED;
	}

	.issue-time {
		color: #8E8E9F;
	}

	.issue-desc {
		font-size: 12px;
		color: #FFFFFF;
		margin: 0;
	}

	.issue-fix {
		font-size: 11px;
		color: #D4FF00;
	}

	/* Readiness Card */
	.readiness-card {
		background: #14141E;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		padding: 16px;
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.readiness-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.readiness-label {
		font-size: 11px;
		font-weight: 700;
		color: #8E8E9F;
		letter-spacing: 0.06em;
	}

	.readiness-pct {
		font-size: 20px;
		font-weight: 800;
		color: #D4FF00;
	}

	.readiness-track {
		height: 6px;
		background: rgba(255, 255, 255, 0.08);
		border-radius: 3px;
		overflow: hidden;
	}

	.readiness-fill {
		height: 100%;
		background: #D4FF00;
		border-radius: 3px;
		transition: width 0.3s ease;
	}

	.readiness-sub {
		font-size: 12px;
		color: #EDEDED;
	}

	/* QA Table */
	.qa-checks-table {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.qa-row {
		background: #14141E;
		border: 1px solid rgba(255, 255, 255, 0.06);
		border-radius: 6px;
		padding: 12px 14px;
		display: flex;
		align-items: flex-start;
		gap: 12px;
	}

	.qa-status-icon {
		margin-top: 2px;
	}

	.qa-content {
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.qa-title-row {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.qa-name {
		font-size: 12px;
		font-weight: 700;
		color: #FFFFFF;
	}

	.qa-val {
		font-size: 12px;
		font-weight: 600;
		color: #D4FF00;
	}

	.qa-details {
		font-size: 11px;
		color: #8E8E9F;
	}

	.qa-remedy {
		font-size: 11px;
		color: #F59E0B;
	}

	/* Common elements */
	.empty-clean-state, .loading-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		padding: 40px;
		gap: 12px;
		text-align: center;
		color: #8E8E9F;
		font-size: 13px;
	}

	:global(.text-acid) {
		color: #D4FF00;
	}

	:global(.spinning) {
		animation: spin 1s linear infinite;
	}

	@keyframes spin {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	.dialog-footer {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 14px 20px;
		border-top: 1px solid rgba(255, 255, 255, 0.08);
		background: #12121A;
	}

	.btn-primary, .btn-secondary {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		font-size: 12px;
		font-weight: 700;
		padding: 8px 16px;
		border-radius: 4px;
		cursor: pointer;
		text-decoration: none;
		transition: all 0.15s ease;
	}

	.btn-primary {
		background: #D4FF00;
		color: #0A0A0E;
		border: 1px solid #D4FF00;
	}

	.btn-primary:hover:not(:disabled) {
		background: #e1ff33;
	}

	.btn-secondary {
		background: #1B1B26;
		color: #EDEDED;
		border: 1px solid rgba(255, 255, 255, 0.12);
	}

	.btn-secondary:hover:not(:disabled) {
		background: #252533;
		color: #FFFFFF;
	}

	button:disabled {
		opacity: 0.5;
		cursor: not-allowed;
	}
</style>
