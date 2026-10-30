<script lang="ts">
	import { system } from '$lib/stores/systemStore.svelte';
	import { X, RefreshCw, Cpu, HardDrive, Video, Server, CheckCircle2, AlertTriangle, XCircle, HelpCircle } from 'lucide-svelte';

	function getStatusIcon(status: string) {
		switch (status) {
			case 'AVAILABLE':
				return CheckCircle2;
			case 'DEGRADED':
				return AlertTriangle;
			case 'UNAVAILABLE':
				return XCircle;
			default:
				return HelpCircle;
		}
	}

	function getStatusClass(status: string) {
		switch (status) {
			case 'AVAILABLE':
				return 'status-available';
			case 'DEGRADED':
				return 'status-degraded';
			case 'UNAVAILABLE':
				return 'status-unavailable';
			default:
				return 'status-unknown';
		}
	}
</script>

<svelte:window onkeydown={(e) => { if (e.key === 'Escape') system.closeModal(); }} />

{#if system.isModalOpen}
	<!-- Backdrop -->
	<div
		class="modal-backdrop"
		role="button"
		tabindex="0"
		aria-label="Close hardware status modal"
		onclick={() => system.closeModal()}
		onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') system.closeModal(); }}
	></div>

	<!-- Modal Container -->
	<div class="hardware-modal" role="dialog" aria-modal="true" aria-labelledby="hw-title">
		<!-- Header -->
		<div class="modal-header">
			<div class="header-info">
				<div class="status-indicator-row">
					<span class="live-dot" class:online={system.backendConnected}></span>
					<span class="tag-label">
						{system.backendConnected ? 'FASTAPI BACKEND ONLINE' : 'CLIENT PROXY MODE (STANDALONE)'}
					</span>
				</div>
				<h2 id="hw-title" class="modal-title">SYSTEM CAPABILITY MATRIX</h2>
			</div>

			<div class="header-actions">
				<button
					type="button"
					class="refresh-btn"
					onclick={() => system.refresh()}
					disabled={system.isLoading}
					title="Probe host hardware, FFmpeg, and GPU again"
				>
					<RefreshCw size={14} class={system.isLoading ? 'spin-icon' : ''} />
					<span>{system.isLoading ? 'DETECTING...' : 'RE-PROBE'}</span>
				</button>
				<button
					type="button"
					class="close-btn"
					onclick={() => system.closeModal()}
					aria-label="Close modal"
				>
					<X size={18} />
				</button>
			</div>
		</div>

		<!-- Body -->
		<div class="modal-body">
			{#if system.capabilities}
				{@const cap = system.capabilities}

				<!-- Encoding Summary Callout -->
				<div class="encoding-callout" class:hardware={system.isHardwareAccelerated}>
					<div class="callout-left">
						<span class="callout-badge">ACTIVE ENCODER PIPELINE</span>
						<span class="callout-method">{cap.active_encoding_method}</span>
						<p class="callout-desc">{cap.active_encoding_summary}</p>
					</div>
					<div class="callout-right">
						<span class="res-label">MAX RECOMMENDED INGEST</span>
						<span class="res-val">{cap.max_recommended_input_resolution}</span>
					</div>
				</div>

				<!-- 4-Card Hardware Grid -->
				<div class="hardware-grid">
					<!-- CPU Card -->
					<div class="hw-card">
						<div class="card-top">
							<Cpu size={16} class="card-icon" />
							<span class="card-name">PROCESSOR (CPU)</span>
							<span class="status-pill {getStatusClass(cap.cpu.status)}">{cap.cpu.status}</span>
						</div>
						<div class="card-metric-val">{cap.cpu.logical_cores} THREADS</div>
						<div class="card-sub">{cap.cpu.physical_cores} Cores • {cap.cpu.architecture}</div>
						<div class="card-detail-line">{cap.cpu.model}</div>
						{#if cap.cpu.utilization_percent !== null}
							<div class="meter-bar-wrapper">
								<div class="meter-bar" style="width: {cap.cpu.utilization_percent}%"></div>
							</div>
							<span class="meter-legend">{cap.cpu.utilization_percent.toFixed(1)}% Load</span>
						{/if}
					</div>

					<!-- GPU / NVENC Card -->
					<div class="hw-card">
						<div class="card-top">
							<Server size={16} class="card-icon" />
							<span class="card-name">NVIDIA GPU / NVENC</span>
							<span class="status-pill {getStatusClass(cap.nvenc_hardware_acceleration)}">
								{cap.nvenc_hardware_acceleration}
							</span>
						</div>
						{#if cap.gpu.detected && cap.gpu.name}
							<div class="card-metric-val">{cap.gpu.name}</div>
							<div class="card-sub">Driver: {cap.gpu.driver_version || 'Detected'}</div>
							{#if cap.gpu.vram_total_mb}
								<div class="card-detail-line">VRAM: {cap.gpu.vram_total_mb} MB ({cap.gpu.vram_free_mb} MB free)</div>
							{/if}
						{:else}
							<div class="card-metric-val muted-val">NO NVIDIA GPU</div>
							<div class="card-sub">NVENC Hardware Disabled</div>
							<div class="card-detail-line warn-text">Using software encoding (CPU) for render pipelines</div>
						{/if}
					</div>

					<!-- Memory Card -->
					<div class="hw-card">
						<div class="card-top">
							<HardDrive size={16} class="card-icon" />
							<span class="card-name">SYSTEM RAM</span>
							<span class="status-pill {getStatusClass(cap.memory.status)}">{cap.memory.status}</span>
						</div>
						<div class="card-metric-val">{(cap.memory.total_mb / 1024).toFixed(1)} GB TOTAL</div>
						<div class="card-sub">{(cap.memory.available_mb / 1024).toFixed(1)} GB Available</div>
						<div class="meter-bar-wrapper">
							<div class="meter-bar" style="width: {cap.memory.percent_used}%"></div>
						</div>
						<span class="meter-legend">{cap.memory.percent_used.toFixed(1)}% Allocated</span>
					</div>

					<!-- FFmpeg & Media Pipeline Card -->
					<div class="hw-card">
						<div class="card-top">
							<Video size={16} class="card-icon" />
							<span class="card-name">FFMPEG & MEDIA ENGINE</span>
							<span class="status-pill {getStatusClass(cap.ffmpeg_status)}">{cap.ffmpeg_status}</span>
						</div>
						<div class="card-metric-val">{cap.ffmpeg_available ? 'FFMPEG AVAILABLE' : 'NOT DETECTED'}</div>
						<div class="card-sub">FFprobe: {cap.ffprobe_status}</div>
						<div class="card-detail-line">
							Whisper Transcription: <span class="whisper-status {getStatusClass(cap.whisper.status)}">{cap.whisper.status}</span>
						</div>
					</div>
				</div>

				<!-- Codec & Encoder Detail Table -->
				<div class="encoders-section">
					<div class="section-title-row">
						<span class="table-tag">SUPPORTED CODECS & ENCODERS</span>
						<span class="table-sub">Real detection status via host FFmpeg probe</span>
					</div>

					<div class="encoders-table">
						<div class="table-header">
							<span>ENCODER</span>
							<span>CODEC</span>
							<span>TYPE</span>
							<span>STATUS</span>
							<span>CAPABILITY NOTE</span>
						</div>
						{#each Object.entries(cap.encoders) as [encKey, enc]}
							{@const StatusIcon = getStatusIcon(enc.status)}
							<div class="table-row">
								<span class="mono-code">{enc.name}</span>
								<span>{enc.codec}</span>
								<span class="type-badge" class:hw={enc.type === 'hardware'}>{enc.type.toUpperCase()}</span>
								<span class="table-status {getStatusClass(enc.status)}">
									<StatusIcon size={13} />
									<span>{enc.status}</span>
								</span>
								<span class="desc-cell">{enc.description}</span>
							</div>
						{/each}
					</div>
				</div>
			{/if}
		</div>

		<!-- Footer -->
		<div class="modal-footer">
			<span class="footer-note">
				Honest Hardware Diagnostics • Verified directly against host binaries without fabricated benchmarks
			</span>
			<button type="button" class="btn-primary-close" onclick={() => system.closeModal()}>
				Dismiss
			</button>
		</div>
	</div>
{/if}

<style>
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(0, 0, 0, 0.85);
		backdrop-filter: blur(12px);
		z-index: 9998;
	}

	.hardware-modal {
		position: fixed;
		top: 50%;
		left: 50%;
		transform: translate(-50%, -50%);
		width: 90vw;
		max-width: 860px;
		max-height: 88vh;
		background: #08080c;
		border: 1px solid var(--border-medium);
		box-shadow: 0 24px 64px rgba(0, 0, 0, 0.8), 0 0 40px rgba(212, 255, 0, 0.05);
		border-radius: var(--radius-sm);
		z-index: 9999;
		display: flex;
		flex-direction: column;
		overflow: hidden;
		animation: modalFadeIn 0.2s cubic-bezier(0.16, 1, 0.3, 1);
	}

	@keyframes modalFadeIn {
		from { opacity: 0; transform: translate(-50%, -48%) scale(0.98); }
		to { opacity: 1; transform: translate(-50%, -50%) scale(1); }
	}

	.modal-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 1.25rem 1.5rem;
		border-bottom: 1px solid var(--border-subtle);
		background: rgba(255, 255, 255, 0.015);
	}

	.status-indicator-row {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		margin-bottom: 0.25rem;
	}

	.live-dot {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: var(--text-muted);
	}

	.live-dot.online {
		background: var(--color-lime);
		box-shadow: 0 0 8px var(--color-lime);
	}

	.tag-label {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		color: var(--text-muted);
		letter-spacing: 0.1em;
	}

	.modal-title {
		font-family: var(--font-headline);
		font-size: 1.25rem;
		letter-spacing: 0.06em;
		color: var(--text-primary);
		margin: 0;
	}

	.header-actions {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.refresh-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		padding: 0.45rem 0.85rem;
		background: rgba(255, 255, 255, 0.04);
		border: 1px solid var(--border-medium);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.7rem;
		letter-spacing: 0.06em;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.refresh-btn:hover:not(:disabled) {
		background: rgba(212, 255, 0, 0.1);
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	:global(.spin-icon) {
		animation: spin 1s linear infinite;
	}

	@keyframes spin {
		to { transform: rotate(360deg); }
	}

	.close-btn {
		background: none;
		border: none;
		color: var(--text-muted);
		cursor: pointer;
		padding: 0.35rem;
		display: flex;
		align-items: center;
		justify-content: center;
		border-radius: var(--radius-xs);
	}

	.close-btn:hover {
		color: var(--text-primary);
		background: rgba(255, 255, 255, 0.06);
	}

	.modal-body {
		padding: 1.5rem;
		overflow-y: auto;
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
	}

	/* Encoding Callout */
	.encoding-callout {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 1.5rem;
		background: rgba(255, 255, 255, 0.02);
		border: 1px solid var(--border-medium);
		border-left: 3px solid var(--border-medium);
		padding: 1rem 1.25rem;
		border-radius: var(--radius-xs);
	}

	.encoding-callout.hardware {
		border-left-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.02);
	}

	.callout-badge {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		letter-spacing: 0.1em;
		color: var(--text-muted);
	}

	.callout-method {
		display: block;
		font-family: var(--font-headline);
		font-size: 1.15rem;
		color: var(--text-primary);
		letter-spacing: 0.04em;
		margin: 0.15rem 0 0.25rem 0;
	}

	.callout-desc {
		font-family: var(--font-mono);
		font-size: 0.72rem;
		color: var(--text-secondary);
		margin: 0;
	}

	.res-label {
		display: block;
		font-family: var(--font-mono);
		font-size: 0.62rem;
		letter-spacing: 0.08em;
		color: var(--text-muted);
		text-align: right;
	}

	.res-val {
		display: block;
		font-family: var(--font-mono);
		font-size: 0.8rem;
		color: var(--color-lime);
		font-weight: 600;
		text-align: right;
	}

	/* Hardware Grid */
	.hardware-grid {
		display: grid;
		grid-template-columns: repeat(2, 1fr);
		gap: 1rem;
	}

	@media (max-width: 640px) {
		.hardware-grid {
			grid-template-columns: 1fr;
		}
	}

	.hw-card {
		background: rgba(255, 255, 255, 0.015);
		border: 1px solid var(--border-subtle);
		padding: 1rem;
		border-radius: var(--radius-xs);
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
	}

	.card-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 0.25rem;
	}

	.card-name {
		font-family: var(--font-mono);
		font-size: 0.68rem;
		letter-spacing: 0.08em;
		color: var(--text-secondary);
		flex: 1;
		margin-left: 0.4rem;
	}

	.status-pill {
		font-family: var(--font-mono);
		font-size: 0.6rem;
		letter-spacing: 0.08em;
		padding: 2px 6px;
		border-radius: 2px;
		font-weight: 600;
	}

	.status-available {
		background: rgba(212, 255, 0, 0.12);
		color: var(--color-lime);
		border: 1px solid rgba(212, 255, 0, 0.3);
	}

	.status-degraded {
		background: rgba(255, 170, 0, 0.12);
		color: #ffaa00;
		border: 1px solid rgba(255, 170, 0, 0.3);
	}

	.status-unavailable {
		background: rgba(255, 60, 60, 0.1);
		color: #ff6b6b;
		border: 1px solid rgba(255, 60, 60, 0.25);
	}

	.card-metric-val {
		font-family: var(--font-headline);
		font-size: 1.05rem;
		color: var(--text-primary);
		letter-spacing: 0.03em;
	}

	.muted-val {
		color: var(--text-muted);
	}

	.card-sub {
		font-family: var(--font-mono);
		font-size: 0.72rem;
		color: var(--text-secondary);
	}

	.card-detail-line {
		font-family: var(--font-mono);
		font-size: 0.68rem;
		color: var(--text-muted);
		word-break: break-word;
	}

	.warn-text {
		color: #e09f3e;
	}

	.meter-bar-wrapper {
		width: 100%;
		height: 4px;
		background: rgba(255, 255, 255, 0.08);
		border-radius: 2px;
		overflow: hidden;
		margin-top: 0.4rem;
	}

	.meter-bar {
		height: 100%;
		background: var(--color-lime);
		transition: width 0.3s ease;
	}

	.meter-legend {
		font-family: var(--font-mono);
		font-size: 0.62rem;
		color: var(--text-muted);
	}

	/* Encoders Table */
	.encoders-section {
		display: flex;
		flex-direction: column;
		gap: 0.6rem;
		margin-top: 0.5rem;
	}

	.section-title-row {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
	}

	.table-tag {
		font-family: var(--font-mono);
		font-size: 0.68rem;
		letter-spacing: 0.1em;
		color: var(--text-primary);
		font-weight: 600;
	}

	.table-sub {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		color: var(--text-muted);
	}

	.encoders-table {
		border: 1px solid var(--border-subtle);
		background: rgba(255, 255, 255, 0.01);
		border-radius: var(--radius-xs);
		overflow: hidden;
	}

	.table-header,
	.table-row {
		display: grid;
		grid-template-columns: 110px 110px 90px 110px 1fr;
		padding: 0.55rem 0.85rem;
		align-items: center;
		font-family: var(--font-mono);
		font-size: 0.7rem;
		gap: 0.75rem;
	}

	.table-header {
		background: rgba(255, 255, 255, 0.03);
		border-bottom: 1px solid var(--border-subtle);
		font-size: 0.62rem;
		letter-spacing: 0.08em;
		color: var(--text-muted);
		font-weight: 600;
	}

	.table-row:not(:last-child) {
		border-bottom: 1px solid rgba(255, 255, 255, 0.03);
	}

	.mono-code {
		color: var(--text-primary);
		font-weight: 600;
	}

	.type-badge {
		font-size: 0.58rem;
		padding: 1px 5px;
		border-radius: 2px;
		background: rgba(255, 255, 255, 0.05);
		color: var(--text-muted);
		width: fit-content;
	}

	.type-badge.hw {
		background: rgba(212, 255, 0, 0.1);
		color: var(--color-lime);
	}

	.table-status {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		font-size: 0.65rem;
		font-weight: 600;
	}

	.desc-cell {
		color: var(--text-muted);
		font-size: 0.68rem;
	}

	/* Modal Footer */
	.modal-footer {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 1rem 1.5rem;
		border-top: 1px solid var(--border-subtle);
		background: rgba(255, 255, 255, 0.015);
	}

	.footer-note {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		color: var(--text-muted);
	}

	.btn-primary-close {
		padding: 0.45rem 1.15rem;
		background: var(--color-lime);
		color: #050507;
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 600;
		border: none;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: background 0.15s ease;
	}

	.btn-primary-close:hover {
		background: #b8e000;
	}
</style>
