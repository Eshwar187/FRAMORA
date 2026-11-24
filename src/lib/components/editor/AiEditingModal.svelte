<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { onMount, tick } from 'svelte';

	let promptInput = $state<string>('');
	let revisionInput = $state<string>('');
	let showRevisionInput = $state<boolean>(false);
	let inputElement: HTMLTextAreaElement | null = $state(null);
	let conversationContainer: HTMLDivElement | null = $state(null);

	const defaultSuggestions = [
		'Remove silences longer than 0.6 seconds',
		'Remove repeated takes',
		'Tighten the introduction',
		'Create a stronger opening hook',
		'Remove filler words like um and uh',
		'Convert framing to 9:16 vertical shorts',
		'Suggest contextual B-roll footage',
		'Trim the first clip to 8 seconds',
		'Set audio volume to -6dB',
		'Keep the most informative statements'
	];

	onMount(() => {
		if (editor.isAiPanelOpen && inputElement) {
			inputElement.focus();
		}
	});

	$effect(() => {
		if (editor.aiConversationHistory.length > 0 && conversationContainer) {
			tick().then(() => {
				if (conversationContainer) {
					conversationContainer.scrollTop = conversationContainer.scrollHeight;
				}
			});
		}
	});

	function handleSubmit(e?: Event) {
		if (e) e.preventDefault();
		if (!promptInput.trim() || editor.isGeneratingPlan) return;
		const query = promptInput;
		promptInput = '';
		editor.submitAiInstruction(query);
	}

	function handleRevisionSubmit(e?: Event) {
		if (e) e.preventDefault();
		if (!revisionInput.trim() || editor.isRevisingPlan) return;
		const feedback = revisionInput;
		revisionInput = '';
		showRevisionInput = false;
		editor.reviseCurrentAiPlan(feedback);
	}

	function handleSuggestionClick(suggestion: string) {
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
		class="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-sm p-4 overflow-y-auto animate-fade-in"
		role="dialog"
		aria-modal="true"
		aria-labelledby="ai-modal-title"
	>
		<!-- Modal Dialog Box -->
		<div
			class="relative w-full max-w-3xl bg-[#0F0F12] border border-[#27272A] rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[92vh]"
		>
			<!-- Header -->
			<div class="flex items-center justify-between px-6 py-4 border-b border-[#1F1F23] bg-[#141418]">
				<div class="flex items-center gap-3">
					<div class="w-9 h-9 rounded-xl bg-[#D4FF00]/10 border border-[#D4FF00]/30 flex items-center justify-center text-[#D4FF00] shadow-sm">
						<svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
							<path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
						</svg>
					</div>
					<div>
						<h2 id="ai-modal-title" class="text-sm font-bold uppercase tracking-wider text-white flex items-center gap-2">
							AI Edit Copilot
							<span class="text-[10px] font-mono px-2 py-0.5 rounded-full bg-[#1C1C22] text-[#D4FF00] border border-[#D4FF00]/20">PHASE 2J.2</span>
						</h2>
						<p class="text-xs text-[#71717A]">
							Natural-language timeline operations with conversational refinement & instant undo
						</p>
					</div>
				</div>

				<div class="flex items-center gap-2">
					{#if editor.lastAppliedPlanId}
						<button
							type="button"
							onclick={() => editor.undoLastAiPlan()}
							disabled={editor.isUndoingPlan}
							class="px-2.5 py-1.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-300 hover:bg-amber-500/20 text-xs font-mono font-bold transition-all flex items-center gap-1.5"
							title="Undo previously applied AI plan"
						>
							<svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
								<polyline points="1 4 1 10 7 10"></polyline>
								<path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"></path>
							</svg>
							<span>{editor.isUndoingPlan ? 'Undoing...' : 'Undo Last Plan'}</span>
						</button>
					{/if}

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
			</div>

			<!-- Body -->
			<div class="p-6 overflow-y-auto space-y-5 flex-1 min-h-0 text-sm">
				<!-- Conversation Stream (if any) -->
				{#if editor.aiConversationHistory.length > 0}
					<div
						bind:this={conversationContainer}
						class="space-y-3 max-h-56 overflow-y-auto p-3.5 bg-[#121216] border border-[#232328] rounded-xl text-xs font-mono"
					>
						<div class="flex items-center justify-between text-[11px] text-[#71717A] pb-2 border-b border-[#232328]">
							<span>Conversation History ({editor.aiConversationHistory.length} turns)</span>
							<button
								type="button"
								onclick={() => editor.clearAiConversation()}
								class="text-[10px] text-[#A1A1AA] hover:text-red-400 underline transition-colors"
							>
								Clear
							</button>
						</div>
						{#each editor.aiConversationHistory as msg}
							<div class="flex gap-2.5 {msg.role === 'user' ? 'justify-end' : 'justify-start'}">
								{#if msg.role === 'assistant'}
									<div class="w-5 h-5 rounded-full bg-[#D4FF00]/20 text-[#D4FF00] flex items-center justify-center shrink-0 text-[10px] font-bold mt-0.5">
										AI
									</div>
								{/if}
								<div
									class="max-w-[85%] rounded-lg p-2.5 {msg.role === 'user'
										? 'bg-[#27272A] text-white'
										: 'bg-[#18181C] border border-[#27272A] text-[#D4D4D8]'}"
								>
									<p class="leading-relaxed whitespace-pre-wrap">{msg.content}</p>
								</div>
								{#if msg.role === 'user'}
									<div class="w-5 h-5 rounded-full bg-[#3F3F46] text-[#A1A1AA] flex items-center justify-center shrink-0 text-[10px] font-bold mt-0.5">
										You
									</div>
								{/if}
							</div>
						{/each}
					</div>
				{/if}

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
							placeholder="e.g. Remove repeated takes and long silences, tighten the intro, or convert to 9:16 vertical..."
							rows="3"
							disabled={editor.isGeneratingPlan || editor.isApplyingPlan || editor.isRevisingPlan}
							class="w-full bg-[#18181B] border border-[#27272A] focus:border-[#D4FF00] rounded-xl p-3.5 text-white placeholder-[#52525B] text-xs font-mono focus:outline-none focus:ring-1 focus:ring-[#D4FF00] resize-none disabled:opacity-50"
						></textarea>

						<div class="absolute right-3 bottom-3 flex items-center gap-2">
							<span class="text-[10px] font-mono text-[#52525B] hidden sm:inline">⌘+Enter / Ctrl+Enter</span>
							<button
								type="submit"
								disabled={!promptInput.trim() || editor.isGeneratingPlan || editor.isApplyingPlan}
								class="px-3.5 py-1.5 bg-[#D4FF00] hover:bg-[#bce000] disabled:bg-[#27272A] text-black disabled:text-[#52525B] font-mono font-bold text-xs rounded-lg transition-all flex items-center gap-1.5 shadow-sm"
							>
								{#if editor.isGeneratingPlan}
									<svg class="animate-spin w-3.5 h-3.5 text-black" viewBox="0 0 24 24" fill="none" stroke="currentColor">
										<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
										<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
									</svg>
									<span>Analyzing & Planning...</span>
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
								disabled={editor.isGeneratingPlan || editor.isApplyingPlan || editor.isRevisingPlan}
								class="px-2.5 py-1 rounded-lg bg-[#18181B] hover:bg-[#27272A] border border-[#27272A] hover:border-[#3F3F46] text-[#A1A1AA] hover:text-[#D4FF00] text-xs font-mono transition-colors text-left"
							>
								{suggestion}
							</button>
						{/each}
					</div>
				</div>

				<!-- Error / Alert Banner -->
				{#if editor.aiPlanError}
					<div class="p-3.5 rounded-xl bg-red-950/40 border border-red-500/30 text-red-200 text-xs flex items-start gap-2.5">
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
							<span class="text-xs font-mono uppercase tracking-wider text-[#D4FF00] flex items-center gap-1.5 font-bold">
								<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
									<polyline points="9 11 12 14 22 4"></polyline>
									<path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"></path>
								</svg>
								Proposed Plan: {editor.activeEditPlan.intent_detected}
							</span>
							<div class="flex items-center gap-2">
								{#if editor.activeEditPlan.confidence_score}
									<span class="text-[10px] font-mono px-2 py-0.5 rounded bg-[#18181B] text-[#D4FF00] border border-[#27272A]">
										{(editor.activeEditPlan.confidence_score * 100).toFixed(0)}% Confidence
									</span>
								{/if}
								<span class="text-[11px] font-mono text-[#71717A]">
									Base: v{editor.activeEditPlan.base_version}
								</span>
							</div>
						</div>

						<!-- Evidence & Goal Interpretation -->
						{#if editor.activeEditPlan.interpreted_goal || editor.activeEditPlan.evidence_summary}
							<div class="p-3 bg-[#16161B] border border-[#27272A] rounded-xl text-xs space-y-1.5 font-mono">
								{#if editor.activeEditPlan.interpreted_goal}
									<div class="text-[#D4D4D8]">
										<span class="text-[#71717A] uppercase text-[10px]">Interpreted Goal:</span> {editor.activeEditPlan.interpreted_goal}
									</div>
								{/if}
								{#if editor.activeEditPlan.evidence_summary}
									<div class="text-[#A1A1AA] text-[11px]">
										<span class="text-[#71717A] uppercase text-[10px]">Evidence Used:</span> {editor.activeEditPlan.evidence_summary}
									</div>
								{/if}
							</div>
						{/if}

						<!-- Unsupported Actions / Warnings -->
						{#if editor.activeEditPlan.unsupported_actions && editor.activeEditPlan.unsupported_actions.length > 0}
							<div class="p-3 bg-amber-950/30 border border-amber-500/30 rounded-xl text-xs space-y-1">
								<span class="font-bold font-mono text-amber-400 text-[11px] uppercase flex items-center gap-1.5">
									<svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
										<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
										<line x1="12" y1="9" x2="12" y2="13"/>
										<line x1="12" y1="17" x2="12.01" y2="17"/>
									</svg>
									Unsupported Direct Operations (Zero Fabrication):
								</span>
								<ul class="list-disc list-inside text-amber-300/80 text-[11px] font-mono space-y-0.5">
									{#each editor.activeEditPlan.unsupported_actions as unsupp}
										<li>{unsupp}</li>
									{/each}
								</ul>
							</div>
						{/if}

						<!-- Plan Summary Box -->
						<div class="p-3.5 bg-[#141418] border border-[#27272A] rounded-xl space-y-2">
							<p class="text-xs text-[#E4E4E7] leading-relaxed">
								{editor.activeEditPlan.preview.summary}
							</p>

							<!-- Metrics Grid -->
							<div class="grid grid-cols-3 gap-2 pt-2 border-t border-[#27272A]/50 text-center font-mono">
								<div class="bg-[#18181B] p-2 rounded-lg border border-[#27272A]/40">
									<div class="text-[10px] text-[#71717A] uppercase">Initial Duration</div>
									<div class="text-xs text-white font-bold">{editor.activeEditPlan.preview.initial_duration_seconds.toFixed(2)}s</div>
								</div>
								<div class="bg-[#18181B] p-2 rounded-lg border border-[#27272A]/40">
									<div class="text-[10px] text-[#71717A] uppercase">Proposed Duration</div>
									<div class="text-xs text-[#D4FF00] font-bold">{editor.activeEditPlan.preview.proposed_duration_seconds.toFixed(2)}s</div>
								</div>
								<div class="bg-[#18181B] p-2 rounded-lg border border-[#27272A]/40">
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
										<div class="p-2 rounded-lg bg-[#18181B] border border-[#27272A] text-xs font-mono space-y-1">
											<div class="flex items-center justify-between text-white">
												<div class="flex items-center gap-2">
													<span class="text-[10px] text-[#71717A]">#{i + 1}</span>
													<span class="px-1.5 py-0.5 rounded bg-[#27272A] text-[#D4FF00] text-[10px] font-bold uppercase">{op.type}</span>
													<span class="truncate max-w-[280px] text-[#D4D4D8]">{op.description}</span>
												</div>
												{#if op.expected_timeline_effect}
													<span class="text-[10px] text-[#71717A]">{op.expected_timeline_effect}</span>
												{/if}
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
										<div class="p-2.5 rounded-lg bg-[#18181B] border border-[#27272A] text-xs font-mono space-y-1">
											<div class="text-[#D4FF00] font-bold">{item.name}</div>
											<div class="grid grid-cols-2 gap-2 text-[11px]">
												<div class="text-[#A1A1AA]">
													<span class="text-[#71717A]">Before:</span> {item.before_summary}
												</div>
												<div class="text-[#D4FF00]/90">
													<span class="text-[#71717A]">After:</span> {item.after_summary}
												</div>
											</div>
										</div>
									{/each}
								</div>
							</div>
						{/if}

						<!-- Revision Input (Toggleable) -->
						{#if showRevisionInput}
							<div class="p-3 bg-[#18181C] border border-[#27272A] rounded-xl space-y-2 animate-fade-in">
								<label for="revision-input" class="block text-xs font-mono uppercase text-[#A1A1AA]">
									Refine or Adjust This Plan:
								</label>
								<div class="flex gap-2">
									<input
										id="revision-input"
										type="text"
										bind:value={revisionInput}
										placeholder="e.g. Keep a 0.2s pause between sentences, don't cut the intro..."
										disabled={editor.isRevisingPlan}
										class="flex-1 bg-[#121214] border border-[#27272A] focus:border-[#D4FF00] rounded-lg px-3 py-1.5 text-xs text-white placeholder-[#52525B] font-mono focus:outline-none"
									/>
									<button
										type="button"
										onclick={handleRevisionSubmit}
										disabled={!revisionInput.trim() || editor.isRevisingPlan}
										class="px-3 py-1.5 bg-[#D4FF00] text-black font-mono font-bold text-xs rounded-lg hover:bg-[#bce000] disabled:opacity-50"
									>
										{editor.isRevisingPlan ? 'Revising...' : 'Update Plan'}
									</button>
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

				<div class="flex items-center gap-2">
					{#if editor.activeEditPlan}
						<button
							type="button"
							onclick={() => (showRevisionInput = !showRevisionInput)}
							class="px-3 py-2 rounded-lg bg-[#27272A] hover:bg-[#3F3F46] text-[#A1A1AA] hover:text-white font-mono text-xs font-bold transition-colors flex items-center gap-1.5"
						>
							<svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
								<path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path>
								<path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path>
							</svg>
							<span>{showRevisionInput ? 'Cancel Refine' : 'Refine Plan'}</span>
						</button>

						<button
							type="button"
							onclick={() => editor.rejectCurrentAiPlan()}
							disabled={editor.isApplyingPlan}
							class="px-3 py-2 rounded-lg bg-[#27272A] hover:bg-[#3F3F46] text-[#A1A1AA] hover:text-white font-mono text-xs font-bold transition-colors"
						>
							Reject Plan
						</button>

						<button
							type="button"
							onclick={() => editor.applyCurrentAiPlan()}
							disabled={!editor.activeEditPlan.validation.is_valid || editor.isApplyingPlan}
							class="px-5 py-2 rounded-lg bg-[#D4FF00] hover:bg-[#bce000] disabled:bg-[#27272A] text-black disabled:text-[#52525B] font-mono text-xs font-bold transition-all shadow-md flex items-center gap-2"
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
