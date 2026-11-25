<script lang="ts">
	import { ingest } from '$lib/stores/ingestStore.svelte';
	import { Terminal, Copy, Check } from 'lucide-svelte';

	let logContainerRef = $state<HTMLDivElement | null>(null);
	let copied = $state(false);

	$effect(() => {
		// Auto scroll to bottom when new logs arrive
		if (logContainerRef && ingest.logs.length > 0) {
			logContainerRef.scrollTop = logContainerRef.scrollHeight;
		}
	});

	function copyLogs() {
		const text = ingest.logs.map((l) => `[${l.timestamp}] [${l.stage.toUpperCase()}] ${l.message}`).join('\n');
		navigator.clipboard.writeText(text).then(() => {
			copied = true;
			setTimeout(() => (copied = false), 2000);
		});
	}
</script>

<div class="terminal-log-card">
	<div class="terminal-header">
		<div class="header-left">
			<Terminal size={14} class="term-icon" />
			<span class="term-title">PIPELINE ACTIVITY LOG</span>
			<span class="log-count">({ingest.logs.length} EVENTS)</span>
		</div>

		{#if ingest.logs.length > 0}
			<button
				type="button"
				class="btn-copy-logs"
				onclick={copyLogs}
				title="Copy Terminal Logs"
			>
				{#if copied}
					<Check size={12} color="var(--color-lime)" />
					<span class="copied-text">Copied</span>
				{:else}
					<Copy size={12} />
					<span>Copy Logs</span>
				{/if}
			</button>
		{/if}
	</div>

	<!-- Scrollable Terminal Body -->
	<div class="terminal-body" bind:this={logContainerRef}>
		{#if ingest.logs.length === 0}
			<div class="empty-logs">
				<span class="idle-cursor">></span>
				<span>Awaiting ingestion pipeline dispatch...</span>
			</div>
		{:else}
			{#each ingest.logs as log}
				<div class="log-line {log.level}">
					<span class="log-time">[{log.timestamp}]</span>
					<span class="log-stage">[{log.stage.toUpperCase()}]</span>
					<span class="log-msg">{log.message}</span>
				</div>
			{/each}
		{/if}
	</div>
</div>

<style>
	.terminal-log-card {
		display: flex;
		flex-direction: column;
		flex-shrink: 0;
		background: #06060a;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		overflow: hidden;
		font-family: var(--font-mono);
	}

	.terminal-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		background: #0d0d15;
		padding: 0.45rem 0.75rem;
		border-bottom: 1px solid var(--border-subtle);
		user-select: none;
	}

	.header-left {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	:global(.term-icon) {
		color: var(--color-lime);
	}

	.term-title {
		font-size: 0.7rem;
		font-weight: 700;
		letter-spacing: 0.05em;
		color: #fff;
	}

	.log-count {
		font-size: 0.65rem;
		color: var(--text-muted);
	}

	.btn-copy-logs {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		background: transparent;
		border: 1px solid var(--border-subtle);
		color: var(--text-muted);
		font-family: var(--font-mono);
		font-size: 0.65rem;
		padding: 2px 7px;
		border-radius: 2px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.btn-copy-logs:hover {
		color: var(--text-primary);
		border-color: var(--border-medium);
	}

	.copied-text {
		color: var(--color-lime);
	}

	.terminal-body {
		max-height: clamp(110px, 22dvh, 180px);
		min-height: 76px;
		overflow-y: auto;
		overscroll-behavior: contain;
		padding: 0.6rem 0.75rem;
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
		font-size: 0.7rem;
		line-height: 1.4;
	}

	.empty-logs {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		color: var(--text-muted);
	}

	.idle-cursor {
		color: var(--color-lime);
		animation: blink 1s step-start infinite;
	}

	@keyframes blink {
		50% { opacity: 0; }
	}

	.log-line {
		display: flex;
		align-items: flex-start;
		gap: 0.5rem;
		word-break: break-word;
	}

	.log-time {
		color: var(--text-muted);
		flex-shrink: 0;
	}

	.log-stage {
		color: var(--text-secondary);
		flex-shrink: 0;
		font-weight: 600;
	}

	.log-msg {
		color: #e2e8f0;
	}

	.log-line.success .log-stage {
		color: var(--color-lime);
	}

	.log-line.success .log-msg {
		color: var(--color-lime);
	}

	.log-line.error .log-stage, .log-line.error .log-msg {
		color: #ff6b81;
	}

	.log-line.warn .log-stage, .log-line.warn .log-msg {
		color: #ffd166;
	}
</style>
