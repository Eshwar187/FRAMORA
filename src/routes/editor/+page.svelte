<script lang="ts">
	import { onMount } from 'svelte';
	import { editor } from '$lib/stores/editorStore.svelte';
	import { auth } from '$lib/stores/authStore.svelte';
	import { tour } from '$lib/stores/tourStore.svelte';
	import { BRAND } from '$lib/config/brand';
	import EditorHeader from '$lib/components/editor/EditorHeader.svelte';
	import NavigationRail from '$lib/components/editor/NavigationRail.svelte';
	import VideoPreview from '$lib/components/editor/VideoPreview.svelte';
	import ClipBin from '$lib/components/editor/ClipBin.svelte';
	import Inspector from '$lib/components/editor/Inspector.svelte';
	import Timeline from '$lib/components/editor/Timeline.svelte';
	import ExportModal from '$lib/components/editor/ExportModal.svelte';
	import StudioBotGuide from '$lib/components/tour/StudioBotGuide.svelte';
	import VideoIngestModal from '$lib/components/ingest/VideoIngestModal.svelte';
	import VersionHistoryModal from '$lib/components/editor/VersionHistoryModal.svelte';
	import AiEditingModal from '$lib/components/editor/AiEditingModal.svelte';
	import MediaIntelligenceModal from '$lib/components/editor/MediaIntelligenceModal.svelte';
	import IntelligentWorkflowsModal from '$lib/components/editor/IntelligentWorkflowsModal.svelte';
	import FinishingAssistantModal from '$lib/components/editor/FinishingAssistantModal.svelte';

	let isExportModalOpen = $state(false);

	function handleGlobalKeyDown(e: KeyboardEvent) {
		const target = e.target as HTMLElement;
		if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable)) {
			return;
		}
		if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
			e.preventDefault();
			if (editor.isAiPanelOpen) {
				editor.closeAiPanel();
			} else {
				editor.openAiPanel();
			}
		}
	}

	// Initialize Phase 2C backend synchronization & WebSocket once on mount
	onMount(() => {
		const syncResponsivePanels = () => {
			if (window.innerWidth < 1100) {
				editor.isClipBinOpen = false;
				editor.isInspectorOpen = false;
			}
		};
		syncResponsivePanels();
		window.addEventListener('resize', syncResponsivePanels);
		editor.initOrConnectBackendProject();
		return () => {
			window.removeEventListener('resize', syncResponsivePanels);
			editor.disconnectWebSocket();
		};
	});

	// Apply user preferences reactively without re-triggering project initialization
	$effect(() => {
		if (auth.preferences) {
			editor.applyPreferences(auth.preferences);
		}
	});

	// Load default sample clip on initial mount so workspace isn't empty on load
	$effect(() => {
		if (typeof window !== 'undefined') {
			window.scrollTo(0, 0);
			if (document.documentElement) document.documentElement.scrollLeft = 0;
			if (document.body) document.body.scrollLeft = 0;
		}
		if (!editor.currentClip && editor.libraryClips.length > 0) {
			editor.loadClip(editor.libraryClips[0]);
		}

		// Initialize and auto-trigger tour for first-time visitors
		tour.init();
		if (!tour.hasSeenTour) {
			const timer = setTimeout(() => {
				tour.startTour(0);
			}, 600);
			return () => clearTimeout(timer);
		}
	});

	// Unsaved changes warning before tab close or navigation
	$effect(() => {
		if (typeof window === 'undefined') return;
		const handleBeforeUnload = (e: BeforeUnloadEvent) => {
			if (editor.syncStatus === 'dirty') {
				e.preventDefault();
				e.returnValue = 'You have unsaved timeline changes.';
				return e.returnValue;
			}
		};
		window.addEventListener('beforeunload', handleBeforeUnload);
		return () => {
			window.removeEventListener('beforeunload', handleBeforeUnload);
		};
	});

	// Strictly lock window scroll coordinates to (0,0) in editor mode
	$effect(() => {
		if (typeof window === 'undefined') return;

		const forceScrollZero = () => {
			if (window.scrollX !== 0 || window.scrollY !== 0) {
				window.scrollTo(0, 0);
			}
			if (document.documentElement && document.documentElement.scrollLeft !== 0) {
				document.documentElement.scrollLeft = 0;
			}
			if (document.body && document.body.scrollLeft !== 0) {
				document.body.scrollLeft = 0;
			}
		};

		forceScrollZero();
		window.addEventListener('scroll', forceScrollZero, { passive: true });
		window.addEventListener('resize', forceScrollZero, { passive: true });

		return () => {
			window.removeEventListener('scroll', forceScrollZero);
			window.removeEventListener('resize', forceScrollZero);
		};
	});
</script>

<svelte:head>
	<title>{BRAND.name} — Professional Video Workspace</title>
	<meta name="description" content="Cinematic AI video creation and editing studio. Multimodal vertical shorts extraction, speaker tracking, and kinetic captioning." />
</svelte:head>

<div class="workspace-viewport">
	<!-- 1. Compact Project Header -->
	<EditorHeader onExportClick={() => (isExportModalOpen = true)} />

	{#if editor.syncStatus === 'error' && editor.syncErrorMessage}
		<div class="editor-sync-banner" role="alert">
			<span>{editor.syncErrorMessage} — Editing local timeline preview.</span>
			<div class="sync-banner-actions">
				{#if editor.syncErrorMessage.toLowerCase().includes('session') || editor.syncErrorMessage.toLowerCase().includes('sign in')}
					<a href="/login" class="sync-banner-link">Sign In</a>
				{/if}
				<button type="button" class="sync-banner-btn" onclick={() => editor.initOrConnectBackendProject()}>
					Retry Sync
				</button>
			</div>
		</div>
	{/if}

	<!-- 2. Mid Section: Navigation Rail + Clip Bin + Video Preview + Inspector -->
	<div class="workspace-mid-body">
		<!-- Left: Minimal Navigation Rail -->
		<NavigationRail />

		<!-- Left Secondary: Collapsible Clip Bin -->
		{#if editor.isClipBinOpen}
			<ClipBin />
		{/if}

		<!-- Center: Large Video Preview & HUD -->
		<main class="workspace-center-stage">
			<VideoPreview />
		</main>

		<!-- Right: Contextual Inspector -->
		{#if editor.isInspectorOpen}
			<Inspector onTriggerExport={() => (isExportModalOpen = true)} />
		{/if}
	</div>

	<!-- 3. Bottom: Multi-Track Timeline -->
	<Timeline />

	<!-- 4. Export Cloud Render Modal -->
	<ExportModal
		isOpen={isExportModalOpen}
		onClose={() => (isExportModalOpen = false)}
	/>

	<!-- 5. Interactive Studio AI Tour Guide -->
	<StudioBotGuide />

	<!-- 6. Video Ingestion & Processing Pipeline Modal -->
	<VideoIngestModal />

	<!-- 7. Phase 2C Timeline Version History Modal -->
	<VersionHistoryModal />

	<!-- 8. Phase 2D AI Edit Planning Copilot Modal -->
	<AiEditingModal />

	<!-- 9. Phase 2E Multimodal Media Intelligence Modal -->
	<MediaIntelligenceModal />

	<!-- 10. Phase 2F Intelligent Editing Workflows Modal -->
	<IntelligentWorkflowsModal />

	<!-- 11. Phase 2J.5 Professional Finishing & Audio Suite Modal -->
	<FinishingAssistantModal
		isOpen={editor.isFinishingModalOpen}
		onClose={() => editor.closeFinishingModal()}
	/>
</div>

<svelte:window onkeydown={handleGlobalKeyDown} />

<style>
	.workspace-viewport {
		position: fixed;
		inset: 0;
		width: 100%;
		height: 100dvh;
		background: #050508;
		display: flex;
		flex-direction: column;
		overflow: hidden;
		user-select: none;
	}

	.workspace-mid-body {
		flex: 1;
		display: flex;
		min-height: 0; /* allows children to flex-shrink properly */
		position: relative;
		overflow: hidden;
	}

	.workspace-center-stage {
		flex: 1;
		min-width: 0;
		min-height: 0;
		height: 100%;
		display: flex;
		flex-direction: column;
		position: relative;
		background: #030305;
	}

	@media (max-width: 1024px) {
		.workspace-mid-body :global(.clip-bin-drawer) {
			position: absolute;
			left: 52px;
			top: 0;
			bottom: 0;
			z-index: var(--z-drawer);
			box-shadow: var(--shadow-modal);
		}
		.workspace-mid-body :global(.inspector-panel) {
			position: absolute;
			right: 0;
			top: 0;
			bottom: 0;
			z-index: var(--z-drawer);
			box-shadow: var(--shadow-modal);
		}
	}

	.editor-sync-banner {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		padding: 0.35rem 1rem;
		background: rgba(255, 193, 7, 0.12);
		border-bottom: 1px solid rgba(255, 193, 7, 0.35);
		color: #ffd166;
		font-family: var(--font-mono);
		font-size: 0.72rem;
	}

	.sync-banner-actions {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.sync-banner-link,
	.sync-banner-btn {
		padding: 0.15rem 0.55rem;
		border-radius: 3px;
		font-size: 0.68rem;
		font-weight: 600;
		cursor: pointer;
		text-decoration: none;
		background: rgba(255, 209, 102, 0.16);
		border: 1px solid rgba(255, 209, 102, 0.45);
		color: #ffd166;
	}

	@media (max-width: 640px) {
		.workspace-mid-body {
			flex-direction: column;
		}
		.workspace-center-stage {
			height: auto;
			flex: 1;
			width: 100%;
		}
		.workspace-mid-body :global(.clip-bin-drawer),
		.workspace-mid-body :global(.inspector-panel) {
			left: 0;
			right: 0;
			width: 100%;
		}
	}
</style>
