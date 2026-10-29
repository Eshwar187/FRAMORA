<script lang="ts">
	import { BRAND } from '$lib/config/brand';
	import { Terminal, ShieldCheck, Cpu, HardDrive, Check, Zap } from 'lucide-svelte';

	const specsTable = [
		{ category: 'INGESTION ENGINE', key: 'Source Video Formats', value: 'MP4, MOV, MKV, ProRes 422/HQ/4444, REDCODE RAW, Sony XAVC' },
		{ category: 'INGESTION ENGINE', key: 'Max Input Resolution', value: '8192 × 4320 (8K DCI) up to 120 FPS' },
		{ category: 'INGESTION ENGINE', key: 'Color Management', value: 'ACES 1.3 / DCI-P3 / BT.709 / Apple Log / Sony S-Log3' },
		{ category: 'AUDIO INTELLIGENCE', key: 'Transcription Model', value: 'Whisper-Large-v3-Turbo + Phoneme Aligner' },
		{ category: 'AUDIO INTELLIGENCE', key: 'Acoustic Processing', value: '24-bit 96kHz PCM • High-pass / Spectral De-noise • Zero Clipping' },
		{ category: 'AUDIO INTELLIGENCE', key: 'Speaker Diarization', value: 'PyAnnote 3.1 neural speaker embeddings (Up to 12 speakers)' },
		{ category: 'COMPUTER VISION', key: 'Facial Landmark Mesh', value: '468-point 3D dense mesh with head-pose estimation' },
		{ category: 'COMPUTER VISION', key: 'Reframing Curve', value: 'Cubic Hermite motion smoothing with gaze-direction prediction' },
		{ category: 'EXPORT & DELIVERY', key: 'Aspect Ratios', value: '9:16 (Shorts/Reels), 1:1 (Square), 4:5 (Portrait), 16:9 (Cinema)' },
		{ category: 'EXPORT & DELIVERY', key: 'Hardware Acceleration', value: 'NVIDIA NVENC Dual-Encoder / Apple VideoToolbox / Intel QuickSync' }
	];
</script>

<section id="specs" class="specs-section" aria-labelledby="specs-title">
	<div class="specs-container">
		<!-- Section Header -->
		<div class="section-meta-bar">
			<div class="meta-left">
				<span class="pillar-marker">ARCHITECTURE 03</span>
				<h2 id="specs-title" class="section-title">TECHNICAL SPECIFICATIONS</h2>
			</div>
			<div class="meta-right">
				<span class="spec-note">Production Workstation Benchmarks</span>
			</div>
		</div>

		<!-- Specifications Table Matrix -->
		<div class="specs-sheet">
			<div class="sheet-header">
				<div class="sheet-title">
					<Terminal size={14} class="term-icon" />
					<span>{BRAND.name.toUpperCase()} ENGINE MANIFEST v1.0 • COMPILED RELEASE SPEC</span>
				</div>
				<div class="sheet-status">
					<span class="status-dot"></span>
					<span>ACTIVE SPEC</span>
				</div>
			</div>

			<div class="specs-table-body">
				{#each specsTable as row}
					<div class="spec-row">
						<div class="col-category">
							<span class="category-tag">{row.category}</span>
						</div>
						<div class="col-key">
							<span>{row.key}</span>
						</div>
						<div class="col-value">
							<span>{row.value}</span>
						</div>
					</div>
				{/each}
			</div>

			<div class="sheet-footer">
				<div class="footer-note">
					<span>HARDWARE COMPATIBILITY: MAC SILICON M1-M4 • NVIDIA RTX 3080+ • LINUX CLOUD GPU CLUSTER</span>
				</div>
				<div class="footer-latency">
					<span>BENCHMARK: 60 MINUTE 4K MASTER &rarr; 8 VIRAL SHORTS IN &lt; 90 SECONDS</span>
				</div>
			</div>
		</div>
	</div>
</section>

<style>
	.specs-section {
		padding: 6rem 1.5rem;
		background: #050507;
		border-bottom: 1px solid var(--border-subtle);
		position: relative;
	}

	.specs-container {
		max-width: 1320px;
		margin: 0 auto;
	}

	/* Section Header */
	.section-meta-bar {
		display: flex;
		justify-content: space-between;
		align-items: flex-end;
		padding-bottom: 1.5rem;
		border-bottom: 1px solid var(--border-subtle);
		margin-bottom: 3rem;
		flex-wrap: wrap;
		gap: 1rem;
	}

	.pillar-marker {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--color-lime);
		letter-spacing: 0.1em;
		display: block;
		margin-bottom: 0.4rem;
	}

	.section-title {
		font-family: var(--font-display);
		font-size: clamp(2.2rem, 4.5vw, 3.5rem);
		font-weight: 800;
		letter-spacing: 0.02em;
		color: var(--text-primary);
		text-transform: uppercase;
		line-height: 1;
	}

	.spec-note {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--text-muted);
	}

	/* Sheet Table */
	.specs-sheet {
		background: #09090e;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		overflow: hidden;
	}

	.sheet-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 0.85rem 1.25rem;
		background: #111118;
		border-bottom: 1px solid var(--border-subtle);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
	}

	.sheet-title {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		color: var(--text-secondary);
	}

	:global(.term-icon) {
		color: var(--color-lime);
	}

	.sheet-status {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		color: var(--color-lime);
	}

	.status-dot {
		width: 5px;
		height: 5px;
		background: var(--color-lime);
		border-radius: 50%;
	}

	.specs-table-body {
		display: flex;
		flex-direction: column;
	}

	.spec-row {
		display: grid;
		grid-template-columns: 200px 240px 1fr;
		padding: 0.85rem 1.25rem;
		border-bottom: 1px solid var(--border-subtle);
		align-items: center;
		transition: background-color 0.15s ease;
	}

	.spec-row:last-child {
		border-bottom: none;
	}

	.spec-row:hover {
		background: rgba(255, 255, 255, 0.015);
	}

	@media (max-width: 860px) {
		.spec-row {
			grid-template-columns: 1fr;
			gap: 0.35rem;
			padding: 1rem 1.25rem;
		}
	}

	.category-tag {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--color-lime);
		background: var(--color-lime-dim);
		padding: 2px 6px;
		border-radius: 1px;
		border: 1px solid var(--color-lime-border);
		letter-spacing: 0.05em;
	}

	.col-key {
		font-family: var(--font-mono);
		font-size: 0.8125rem;
		color: var(--text-primary);
		font-weight: 500;
	}

	.col-value {
		font-family: var(--font-mono);
		font-size: 0.8125rem;
		color: var(--text-secondary);
	}

	.sheet-footer {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 0.85rem 1.25rem;
		background: #060609;
		border-top: 1px solid var(--border-subtle);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-dim);
		flex-wrap: wrap;
		gap: 0.5rem;
	}

	.footer-latency {
		color: var(--color-lime);
	}
</style>
