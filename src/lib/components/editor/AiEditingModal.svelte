<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { onMount } from 'svelte';

	let promptInput = $state<string>('');
	let inputElement: HTMLTextAreaElement | null = $state(null);

	const defaultSuggestions = [
		'Remove the silence from the first 30 seconds',
		'Trim the first clip to 8 seconds',
		'Create a 30-second highlight from the most interesting section',
		'Add a caption track and generate captions from the transcript',
		'Move this clip after the second clip',
		'Set volume to -6dB'
	];

	onMount(() => {
		if (editor.isAiPanelOpen && inputElement) {
			inputElement.focus();
		}
	});

	function handleSubmit(e?: Event) {
		if (e) e.preventDefault();
		if (!promptInput.trim() || editor.isGeneratingPlan) return;
		editor.submitAiInstruction(promptInput);
	}

	function handleSuggestionClick(suggestion: string) {
		promptInput = suggestion;
		editor.submitAiInstruction(suggestion);
	}

	function handleKeyDown(e: KeyboardEvent) {
		if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
			e.preventDefault();
			handleSubmit();
		} else if (e.key === 'Escape') {
			editor.closeAiPanel();
		}
	}
</script>

{#if editor.isAiPanelOpen}
	<!-- Modal Backdrop -->
	<div
		class="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4 overflow-y-auto animate-fade-in"
		role="dialog"
		aria-modal="true"
		aria-labelledby="ai-modal-title"
	>
		<!-- Modal Dialog Box -->
		<div
			class="relative w-full max-w-2xl bg-[#0F0F12] border border-[#27272A] rounded-xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh]"
		>
			<!-- Header -->
			<div class="flex items-center justify-between px-6 py-4 border-b border-[#1F1F23] bg-[#141418]">
				<div class="flex items-center gap-3">
					<div class="w-8 h-8 rounded-lg bg-[#CCFF00]/10 border border-[#CCFF00]/30 flex items-center justify-center text-[#CCFF00]">
						<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
						</svg>
					</div>
					<div>
						<h2 id="ai-modal-title" class="text-sm font-bold uppercase tracking-wider text-white flex items-center gap-2">
							AI Timeline Copilot
							<span class="text-[10px] font-mono px-2 py-0.5 rounded bg-[#27272A] text-[#A1A1AA]">PHASE 2D</span>
						</h2>
						<p class="text-xs text-[#71717A]">
							Natural-language timeline operations on non-destructive geometry
						</p>
					</div>
				</div>

				<button
					type="button"
					onclick={() => editor.closeAiPanel()}
					class="p-1.5 rounded-lg text-[#71717A] hover:text-white hover:bg-[#27272A] transition-colors"
					aria-label="Close dialog"
				>
					<svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						<line x1="18" y1="6" x2="6" y2="18"></line>
						<line x1="6" y1="6" x2="18" y2="18"></line>
					</svg>
				</button>
			</div>

			<!-- Body -->
			<div class="p-6 overflow-y-auto space-y-5 flex-1 min-h-0 text-sm">
				<!-- Prompt Input Form -->
				<form onsubmit={handleSubmit} class="space-y-3">
					<label for="ai-prompt-input" class="block text-xs font-mono uppercase tracking-wider text-[#A1A1AA]">
						Editing Instruction
					</label>
					<div class="relative">
						<textarea
							id="ai-prompt-input"
							bind:this={inputElement}
							bind:value={promptInput}
							onkeydown={handleKeyDown}
							placeholder="e.g. Trim the first clip to 8 seconds, or remove silences from intro..."
							rows="3"
							disabled={editor.isGeneratingPlan || editor.isApplyingPlan}
							class="w-full bg-[#18181B] border border-[#27272A] focus:border-[#CCFF00] rounded-lg p-3 text-white placeholder-[#52525B] text-xs font-mono focus:outline-none focus:ring-1 focus:ring-[#CCFF00] resize-none disabled:opacity-50"
						></textarea>

						<div class="absolute right-3 bottom-3 flex items-center gap-2">
							<span class="text-[10px] font-mono text-[#52525B] hidden sm:inline">⌘+Enter / Ctrl+Enter</span>
							<button
								type="submit"
								disabled={!promptInput.trim() || editor.isGeneratingPlan || editor.isApplyingPlan}
								class="px-3 py-1.5 bg-[#CCFF00] hover:bg-[#b8e600] disabled:bg-[#27272A] text-black disabled:text-[#52525B] font-mono font-bold text-xs rounded transition-all flex items-center gap-1.5 shadow-sm"
							>
								{#if editor.isGeneratingPlan}
									<svg class="animate-spin w-3.5 h-3.5 text-black" viewBox="0 0 24 24" fill="none" stroke="currentColor">
										<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
										<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
									</svg>
									<span>Planning...</span>
								{:else}
									<svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
										<path d="M5 12h14M12 5l7 7-7 7"/>
									</svg>
									<span>Generate Plan</span>
								{/if}
							</button>
						</div>
					</div>
				</form>

				<!-- Suggestion Chips -->
				<div>
					<span class="block text-[11px] font-mono uppercase tracking-wider text-[#71717A] mb-2">
						Suggested Actions:
					</span>
					<div class="flex flex-wrap gap-1.5">
						{#each defaultSuggestions as suggestion}
							<button
								type="button"
								onclick={() => handleSuggestionClick(suggestion)}
								disabled={editor.isGeneratingPlan || editor.isApplyingPlan}
								class="px-2.5 py-1 rounded bg-[#18181B] hover:bg-[#27272A] border border-[#27272A] hover:border-[#3F3F46] text-[#A1A1AA] hover:text-[#CCFF00] text-xs font-mono transition-colors text-left"
							>
								{suggestion}
							</button>
						{/each}
					</div>
				</div>

				<!-- Error / Alert Banner -->
				{#if editor.aiPlanError}
					<div class="p-3.5 rounded-lg bg-red-950/40 border border-red-500/30 text-red-200 text-xs flex items-start gap-2.5">
						<svg class="w-4 h-4 text-red-400 shrink-0 mt-0.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<circle cx="12" cy="12" r="10"></circle>
							<line x1="12" y1="8" x2="12" y2="12"></line>
							<line x1="12" y1="16" x2="12.01" y2="16"></line>
						</svg>
						<div class="space-y-1">
							<span class="font-bold font-mono">Notice:</span>
							<p class="text-red-300/90 leading-relaxed">{editor.aiPlanError}</p>
						</div>
					</div>
				{/if}

				<!-- Proposed Plan Review Card -->
				{#if editor.activeEditPlan}
					<div class="space-y-4 pt-3 border-t border-[#1F1F23] animate-fade-in">
						<div class="flex items-center justify-between">
							<span class="text-xs font-mono uppercase tracking-wider text-[#CCFF00] flex items-center gap-1.5 font-bold">
								<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
									<polyline points="9 11 12 14 22 4"></polyline>
									<path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"></path>
								</svg>
								Proposed Plan: {editor.activeEditPlan.intent_detected}
							</span>
							<span class="text-[11px] font-mono text-[#71717A]">
								Base Version: v{editor.activeEditPlan.base_version}
							</span>
						</div>

						<!-- Plan Summary Box -->
						<div class="p-3.5 bg-[#141418] border border-[#27272A] rounded-lg space-y-2">
							<p class="text-xs text-[#E4E4E7] leading-relaxed">
								{editor.activeEditPlan.preview.summary}
							</p>

							<!-- Metrics Grid -->
							<div class="grid grid-cols-3 gap-2 pt-2 border-t border-[#27272A]/50 text-center font-mono">
								<div class="bg-[#18181B] p-2 rounded border border-[#27272A]/40">
									<div class="text-[10px] text-[#71717A] uppercase">Initial Duration</div>
									<div class="text-xs text-white font-bold">{editor.activeEditPlan.preview.initial_duration_seconds.toFixed(2)}s</div>
								</div>
								<div class="bg-[#18181B] p-2 rounded border border-[#27272A]/40">
									<div class="text-[10px] text-[#71717A] uppercase">Proposed Duration</div>
									<div class="text-xs text-[#CCFF00] font-bold">{editor.activeEditPlan.preview.proposed_duration_seconds.toFixed(2)}s</div>
								</div>
								<div class="bg-[#18181B] p-2 rounded border border-[#27272A]/40">
									<div class="text-[10px] text-[#71717A] uppercase">Net Change</div>
									<div class="text-xs font-bold {editor.activeEditPlan.preview.net_duration_change_seconds < 0 ? 'text-amber-400' : 'text-[#A1A1AA]'}">
										{editor.activeEditPlan.preview.net_duration_change_seconds > 0 ? '+' : ''}{editor.activeEditPlan.preview.net_duration_change_seconds.toFixed(2)}s
									</div>
								</div>
							</div>
						</div>

						<!-- Operations List -->
						{#if editor.activeEditPlan.operations.length > 0}
							<div>
								<span class="block text-[11px] font-mono uppercase tracking-wider text-[#71717A] mb-2">
									Operations ({editor.activeEditPlan.operations.length})
								</span>
								<div class="space-y-1.5 max-h-36 overflow-y-auto pr-1">
									{#each editor.activeEditPlan.operations as op, i}
										<div class="flex items-center justify-between p-2 rounded bg-[#18181B] border border-[#27272A] text-xs font-mono">
											<div class="flex items-center gap-2 text-white">
												<span class="text-[10px] text-[#71717A]">#{i + 1}</span>
												<span class="px-1.5 py-0.5 rounded bg-[#27272A] text-[#CCFF00] text-[10px] font-bold uppercase">{op.type}</span>
												<span class="truncate max-w-[280px] text-[#D4D4D8]">{op.description}</span>
											</div>
										</div>
									{/each}
								</div>
							</div>
						{/if}

						<!-- Before & After Comparison Cards -->
						{#if editor.activeEditPlan.preview.before_after_descriptions.length > 0}
							<div>
								<span class="block text-[11px] font-mono uppercase tracking-wider text-[#71717A] mb-2">
									Timeline Changes Preview
								</span>
								<div class="space-y-1.5 max-h-40 overflow-y-auto pr-1">
									{#each editor.activeEditPlan.preview.before_after_descriptions as item}
										<div class="p-2.5 rounded bg-[#18181B] border border-[#27272A] text-xs font-mono space-y-1">
											<div class="text-[#CCFF00] font-bold">{item.name}</div>
											<div class="grid grid-cols-2 gap-2 text-[11px]">
												<div class="text-[#A1A1AA]">
													<span class="text-[#71717A]">Before:</span> {item.before_summary}
												</div>
												<div class="text-[#CCFF00]/90">
													<span class="text-[#71717A]">After:</span> {item.after_summary}
												</div>
											</div>
										</div>
									{/each}
								</div>
							</div>
						{/if}
					</div>
				{/if}
			</div>

			<!-- Footer Controls -->
			<div class="flex items-center justify-between px-6 py-4 border-t border-[#1F1F23] bg-[#141418]">
				<span class="text-[11px] font-mono text-[#52525B]">
					The timeline is the source of truth. Operations are non-destructive.
				</span>

				<div class="flex items-center gap-3">
					{#if editor.activeEditPlan}
						<button
							type="button"
							onclick={() => editor.rejectCurrentAiPlan()}
							disabled={editor.isApplyingPlan}
							class="px-4 py-2 rounded-lg bg-[#27272A] hover:bg-[#3F3F46] text-[#A1A1AA] hover:text-white font-mono text-xs font-bold transition-colors"
						>
							Reject Plan
						</button>

						<button
							type="button"
							onclick={() => editor.applyCurrentAiPlan()}
							disabled={!editor.activeEditPlan.validation.is_valid || editor.isApplyingPlan}
							class="px-5 py-2 rounded-lg bg-[#CCFF00] hover:bg-[#b8e600] disabled:bg-[#27272A] text-black disabled:text-[#52525B] font-mono text-xs font-bold transition-all shadow-md flex items-center gap-2"
						>
							{#if editor.isApplyingPlan}
								<svg class="animate-spin w-3.5 h-3.5 text-black" viewBox="0 0 24 24" fill="none" stroke="currentColor">
									<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
									<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
								</svg>
								<span>Applying to Timeline...</span>
							{:else}
								<svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
									<path d="M20 6L9 17l-5-5"/>
								</svg>
								<span>Apply Plan (v{editor.activeEditPlan.base_version} → v{editor.activeEditPlan.base_version + 1})</span>
							{/if}
						</button>
					{:else}
						<button
							type="button"
							onclick={() => editor.closeAiPanel()}
							class="px-4 py-2 rounded-lg bg-[#27272A] hover:bg-[#3F3F46] text-[#A1A1AA] hover:text-white font-mono text-xs font-bold transition-colors"
						>
							Close
						</button>
					{/if}
				</div>
			</div>
		</div>
	</div>
{/if}

<style>
	@keyframes fadeIn {
		from { opacity: 0; transform: scale(0.98); }
		to { opacity: 1; transform: scale(1); }
	}
	.animate-fade-in {
		animation: fadeIn 0.15s ease-out forwards;
	}
</style>
