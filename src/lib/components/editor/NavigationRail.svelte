<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import type { EditorTool } from '$lib/types/editor';
	import { 
		MousePointer, Crop, Type, Volume2, VolumeX, 
		Download, Maximize2, Shield, Settings2, Scissors, Flame
	} from 'lucide-svelte';

	const tools: Array<{ id: EditorTool; label: string; shortcut: string; icon: typeof MousePointer }> = [
		{ id: 'select', label: 'Selection Tool', shortcut: 'V', icon: MousePointer },
		{ id: 'crop', label: 'Reframe & Crop', shortcut: 'C', icon: Crop },
		{ id: 'captions', label: 'Kinetic Captions', shortcut: 'T', icon: Type },
		{ id: 'audio', label: 'Audio Cadence', shortcut: 'A', icon: Volume2 },
		{ id: 'export', label: 'Export Mastering', shortcut: 'E', icon: Download }
	];
</script>

<aside class="nav-rail" aria-label="Editor Tools">
	<div class="rail-top">
		{#each tools as tool}
			{@const Icon = tool.icon}
			<button
				type="button"
				class="rail-tool-btn"
				class:active={editor.activeTool === tool.id}
				onclick={() => editor.setTool(tool.id)}
				title="{tool.label} ({tool.shortcut})"
				aria-label={tool.label}
			>
				<Icon size={17} strokeWidth={2.2} />
				<span class="tool-shortcut-badge">{tool.shortcut}</span>
			</button>
		{/each}

		<a
			href="/review"
			class="rail-tool-btn review-rail-link"
			title="AI Highlight Review Studio (R)"
			aria-label="AI Highlight Review Studio"
		>
			<Flame size={17} strokeWidth={2.2} class="flame-icon" />
			<span class="tool-shortcut-badge">R</span>
		</a>

		<a
			href="/captions"
			class="rail-tool-btn captions-rail-link"
			title="Animated Caption Design Studio (K)"
			aria-label="Animated Caption Design Studio"
		>
			<Type size={17} strokeWidth={2.2} />
			<span class="tool-shortcut-badge">K</span>
		</a>

		<a
			href="/export"
			class="rail-tool-btn export-rail-link"
			title="Export & Delivery Suite (D)"
			aria-label="Export & Delivery Suite"
		>
			<Download size={17} strokeWidth={2.2} />
			<span class="tool-shortcut-badge">D</span>
		</a>
	</div>

	<div class="rail-bottom">
		<button
			type="button"
			class="rail-tool-btn"
			class:active={editor.framing.safeZoneOverlay}
			onclick={() => (editor.framing.safeZoneOverlay = !editor.framing.safeZoneOverlay)}
			title="Toggle Platform Safe Margin Guides"
			aria-label="Toggle Safe Zones"
		>
			<Shield size={16} strokeWidth={2} />
		</button>

		<button
			type="button"
			class="rail-tool-btn"
			class:active={editor.isMuted}
			onclick={() => (editor.isMuted = !editor.isMuted)}
			title={editor.isMuted ? 'Unmute Audio (M)' : 'Mute Audio (M)'}
			aria-label="Mute / Unmute"
		>
			{#if editor.isMuted}
				<VolumeX size={16} class="text-alert" />
			{:else}
				<Volume2 size={16} />
			{/if}
		</button>
	</div>
</aside>

<style>
	.nav-rail {
		width: 44px;
		background: #09090d;
		border-right: 1px solid var(--border-subtle);
		display: flex;
		flex-direction: column;
		justify-content: space-between;
		align-items: center;
		padding: 0.5rem 0;
		user-select: none;
		z-index: 10;
	}

	.rail-top, .rail-bottom {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.4rem;
	}

	.rail-tool-btn {
		width: 34px;
		height: 34px;
		background: transparent;
		border: 1px solid transparent;
		color: var(--text-secondary);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		position: relative;
		transition: all 0.15s ease;
	}

	.rail-tool-btn:hover {
		background: #14141d;
		color: var(--text-primary);
		border-color: var(--border-subtle);
	}

	.rail-tool-btn.active {
		background: var(--color-lime);
		color: #000;
		border-color: var(--color-lime);
		box-shadow: 0 0 10px var(--color-lime-glow);
	}

	.tool-shortcut-badge {
		position: absolute;
		bottom: 2px;
		right: 3px;
		font-family: var(--font-mono);
		font-size: 0.45rem;
		opacity: 0.6;
		pointer-events: none;
	}

	.rail-tool-btn.active .tool-shortcut-badge {
		opacity: 0.9;
		color: #000;
		font-weight: 700;
	}

	:global(.text-alert) {
		color: #ff4d6d;
	}

	@media (max-width: 640px) {
		.nav-rail {
			width: 100%;
			height: 42px;
			flex-direction: row;
			justify-content: space-between;
			align-items: center;
			padding: 0 0.5rem;
			border-right: none;
			border-bottom: 1px solid var(--border-medium);
			overflow-x: auto;
			scrollbar-width: none;
			flex-shrink: 0;
		}
		.rail-top,
		.rail-bottom {
			flex-direction: row;
			gap: 0.35rem;
		}
		.rail-divider {
			width: 1px;
			height: 20px;
			margin: 0 0.35rem;
		}
		.rail-tool-btn {
			width: 32px;
			height: 32px;
		}
	}
</style>
