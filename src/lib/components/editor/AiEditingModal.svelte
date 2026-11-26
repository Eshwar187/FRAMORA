<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { onMount, tick } from 'svelte';
	import {
		Sparkles,
		Undo2,
		X,
		ArrowRight,
		Loader2,
		AlertCircle,
		CheckCircle2,
		AlertTriangle,
		Pencil,
		Check
	} from 'lucide-svelte';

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
		if (editor.isAiPanelOpen && inputElement) {
			tick().then(() => inputElement?.focus());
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

<svelte:window
	onkeydown={(e) => {
		if (editor.isAiPanelOpen && e.key === 'Escape') {
			editor.closeAiPanel();
		}
	}}
/>

{#if editor.isAiPanelOpen}
	<div
		class="copilot-backdrop"
		role="dialog"
		aria-modal="true"
		aria-labelledby="ai-modal-title"
		tabindex="-1"
		onclick={(e) => {
			if (e.target === e.currentTarget) editor.closeAiPanel();
		}}
	>
		<div class="copilot-dialog">
			<!-- Header -->
			<header class="copilot-header">
				<div class="copilot-brand">
					<div class="copilot-icon-badge" aria-hidden="true">
						<Sparkles size={17} />
					</div>
					<div class="copilot-title-group">
						<h2 id="ai-modal-title" class="copilot-title">
							AI Edit Copilot
							<span class="copilot-badge">NON-DESTRUCTIVE</span>
						</h2>
						<p class="copilot-subtitle">
							Natural-language timeline operations with conversational refinement &amp; instant undo
						</p>
					</div>
				</div>

				<div class="copilot-header-actions">
					{#if editor.lastAppliedPlanId}
						<button
							type="button"
							onclick={() => editor.undoLastAiPlan()}
							disabled={editor.isUndoingPlan}
							class="copilot-undo-btn"
							title="Undo previously applied AI plan"
						>
							<Undo2 size={13} />
							<span>{editor.isUndoingPlan ? 'Undoing...' : 'Undo Last Plan'}</span>
						</button>
					{/if}

					<button
						type="button"
						onclick={() => editor.closeAiPanel()}
						class="copilot-close-btn"
						aria-label="Close dialog"
						title="Close (Esc)"
					>
						<X size={17} />
					</button>
				</div>
			</header>

			<!-- Scrollable Body -->
			<div class="copilot-body">
				{#if editor.aiConversationHistory.length > 0}
					<div bind:this={conversationContainer} class="copilot-history">
						<div class="history-top-bar">
							<span>Conversation History ({editor.aiConversationHistory.length} turns)</span>
							<button
								type="button"
								onclick={() => editor.clearAiConversation()}
								class="history-clear-btn"
							>
								Clear
							</button>
						</div>

						{#each editor.aiConversationHistory as msg}
							<div class="history-row" class:is-user={msg.role === 'user'}>
								{#if msg.role === 'assistant'}
									<span class="avatar-pill ai">AI</span>
								{/if}
								<div class="history-bubble" class:user-bubble={msg.role === 'user'}>
									<p>{msg.content}</p>
								</div>
								{#if msg.role === 'user'}
									<span class="avatar-pill user">You</span>
								{/if}
							</div>
						{/each}
					</div>
				{/if}

				<!-- Prompt Input Form -->
				<form onsubmit={handleSubmit} class="copilot-form">
					<div class="form-label-row">
						<label for="ai-prompt-input" class="copilot-label">Editing Instruction</label>
						<span class="shortcut-hint">Ctrl+Enter / ⌘+Enter</span>
					</div>

					<textarea
						id="ai-prompt-input"
						bind:this={inputElement}
						bind:value={promptInput}
						onkeydown={handleKeyDown}
						placeholder="e.g. Remove repeated takes and long silences, tighten the intro, or convert to 9:16 vertical..."
						rows="3"
						disabled={editor.isGeneratingPlan || editor.isApplyingPlan || editor.isRevisingPlan}
						class="copilot-textarea"
					></textarea>

					<div class="form-submit-row">
						<button
							type="submit"
							disabled={!promptInput.trim() || editor.isGeneratingPlan || editor.isApplyingPlan}
							class="copilot-generate-btn"
						>
							{#if editor.isGeneratingPlan}
								<Loader2 size={14} class="spin-icon" />
								<span>Analyzing &amp; Planning...</span>
							{:else}
								<span>Generate Plan</span>
								<ArrowRight size={14} />
							{/if}
						</button>
					</div>
				</form>

				<!-- Suggestion Chips -->
				<div class="suggestions-block">
					<span class="copilot-label">Suggested Actions</span>
					<div class="suggestions-grid">
						{#each defaultSuggestions as suggestion}
							<button
								type="button"
								onclick={() => handleSuggestionClick(suggestion)}
								disabled={editor.isGeneratingPlan || editor.isApplyingPlan || editor.isRevisingPlan}
								class="suggestion-chip"
							>
								{suggestion}
							</button>
						{/each}
					</div>
				</div>

				<!-- Error Alert -->
				{#if editor.aiPlanError}
					<div class="copilot-error-box" role="alert">
						<AlertCircle size={16} class="err-icon" />
						<div>
							<span class="err-title">Notice</span>
							<p class="err-body">{editor.aiPlanError}</p>
						</div>
					</div>
				{/if}

				<!-- Proposed Plan Review -->
				{#if editor.activeEditPlan}
					<div class="plan-review-section">
						<div class="plan-header-row">
							<span class="plan-intent">
								<CheckCircle2 size={15} />
								<span>Proposed Plan: {editor.activeEditPlan.intent_detected}</span>
							</span>
							<div class="plan-badges">
								{#if editor.activeEditPlan.confidence_score}
									<span class="plan-confidence">
										{(editor.activeEditPlan.confidence_score * 100).toFixed(0)}% Confidence
									</span>
								{/if}
								<span class="plan-version">Base: v{editor.activeEditPlan.base_version}</span>
							</div>
						</div>

						{#if editor.activeEditPlan.interpreted_goal || editor.activeEditPlan.evidence_summary}
							<div class="plan-meta-card">
								{#if editor.activeEditPlan.interpreted_goal}
									<div>
										<span class="meta-key">Interpreted Goal:</span>
										<span>{editor.activeEditPlan.interpreted_goal}</span>
									</div>
								{/if}
								{#if editor.activeEditPlan.evidence_summary}
									<div class="meta-sub">
										<span class="meta-key">Evidence Used:</span>
										<span>{editor.activeEditPlan.evidence_summary}</span>
									</div>
								{/if}
							</div>
						{/if}

						{#if editor.activeEditPlan.unsupported_actions && editor.activeEditPlan.unsupported_actions.length > 0}
							<div class="plan-warning-box">
								<div class="warning-title">
									<AlertTriangle size={14} />
									<span>Unsupported Direct Operations (Zero Fabrication)</span>
								</div>
								<ul>
									{#each editor.activeEditPlan.unsupported_actions as unsupp}
										<li>{unsupp}</li>
									{/each}
								</ul>
							</div>
						{/if}

						<div class="plan-summary-card">
							<p class="plan-summary-text">{editor.activeEditPlan.preview.summary}</p>
							<div class="plan-metrics-grid">
								<div class="metric-cell">
									<span class="metric-label">Initial Duration</span>
									<span class="metric-value">{editor.activeEditPlan.preview.initial_duration_seconds.toFixed(2)}s</span>
								</div>
								<div class="metric-cell">
									<span class="metric-label">Proposed Duration</span>
									<span class="metric-value lime">{editor.activeEditPlan.preview.proposed_duration_seconds.toFixed(2)}s</span>
								</div>
								<div class="metric-cell">
									<span class="metric-label">Net Change</span>
									<span class="metric-value">
										{editor.activeEditPlan.preview.net_duration_change_seconds > 0 ? '+' : ''}{editor.activeEditPlan.preview.net_duration_change_seconds.toFixed(2)}s
									</span>
								</div>
							</div>
						</div>

						{#if editor.activeEditPlan.operations.length > 0}
							<div class="plan-list-block">
								<span class="copilot-label">Operations ({editor.activeEditPlan.operations.length})</span>
								<div class="plan-scroll-list">
									{#each editor.activeEditPlan.operations as op, i}
										<div class="op-row">
											<span class="op-idx">#{i + 1}</span>
											<span class="op-type">{op.type}</span>
											<span class="op-desc">{op.description}</span>
											{#if op.expected_timeline_effect}
												<span class="op-effect">{op.expected_timeline_effect}</span>
											{/if}
										</div>
									{/each}
								</div>
							</div>
						{/if}

						{#if editor.activeEditPlan.preview.before_after_descriptions.length > 0}
							<div class="plan-list-block">
								<span class="copilot-label">Timeline Changes Preview</span>
								<div class="plan-scroll-list">
									{#each editor.activeEditPlan.preview.before_after_descriptions as item}
										<div class="diff-card">
											<div class="diff-name">{item.name}</div>
											<div class="diff-cols">
												<div><span class="meta-key">Before:</span> {item.before_summary}</div>
												<div class="diff-after"><span class="meta-key">After:</span> {item.after_summary}</div>
											</div>
										</div>
									{/each}
								</div>
							</div>
						{/if}

						{#if showRevisionInput}
							<div class="revision-box">
								<label for="revision-input" class="copilot-label">Refine or Adjust This Plan</label>
								<div class="revision-row">
									<input
										id="revision-input"
										type="text"
										bind:value={revisionInput}
										placeholder="e.g. Keep a 0.2s pause between sentences, don't cut the intro..."
										disabled={editor.isRevisingPlan}
										class="copilot-input"
									/>
									<button
										type="button"
										onclick={handleRevisionSubmit}
										disabled={!revisionInput.trim() || editor.isRevisingPlan}
										class="copilot-generate-btn"
									>
										{editor.isRevisingPlan ? 'Revising...' : 'Update Plan'}
									</button>
								</div>
							</div>
						{/if}
					</div>
				{/if}
			</div>

			<!-- Footer -->
			<footer class="copilot-footer">
				<span class="footer-note">The timeline is the source of truth. Operations are non-destructive.</span>

				<div class="footer-actions">
					{#if editor.activeEditPlan}
						<button
							type="button"
							onclick={() => (showRevisionInput = !showRevisionInput)}
							class="copilot-secondary-btn"
						>
							<Pencil size={13} />
							<span>{showRevisionInput ? 'Cancel Refine' : 'Refine Plan'}</span>
						</button>

						<button
							type="button"
							onclick={() => editor.rejectCurrentAiPlan()}
							disabled={editor.isApplyingPlan}
							class="copilot-secondary-btn"
						>
							Reject Plan
						</button>

						<button
							type="button"
							onclick={() => editor.applyCurrentAiPlan()}
							disabled={!editor.activeEditPlan.validation.is_valid || editor.isApplyingPlan}
							class="copilot-generate-btn"
						>
							{#if editor.isApplyingPlan}
								<Loader2 size={14} class="spin-icon" />
								<span>Applying...</span>
							{:else}
								<Check size={14} />
								<span>Apply Plan (v{editor.activeEditPlan.base_version} → v{editor.activeEditPlan.base_version + 1})</span>
							{/if}
						</button>
					{:else}
						<button type="button" onclick={() => editor.closeAiPanel()} class="copilot-secondary-btn">
							Close
						</button>
					{/if}
				</div>
			</footer>
		</div>
	</div>
{/if}

<style>
	.copilot-backdrop {
		position: fixed;
		inset: 0;
		z-index: var(--z-modal, 60);
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 1rem;
		background: rgba(5, 5, 8, 0.84);
		backdrop-filter: blur(8px);
		overflow-y: auto;
	}

	.copilot-dialog {
		width: 100%;
		max-width: 760px;
		max-height: min(90dvh, 780px);
		background: #0f0f15;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-md);
		box-shadow: 0 24px 64px rgba(0, 0, 0, 0.72);
		display: flex;
		flex-direction: column;
		overflow: hidden;
		animation: copilotIn 0.16s ease-out;
	}

	@keyframes copilotIn {
		from { opacity: 0; transform: translateY(6px) scale(0.985); }
		to { opacity: 1; transform: translateY(0) scale(1); }
	}

	.copilot-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 1rem;
		padding: 0.9rem 1.25rem;
		background: #14141c;
		border-bottom: 1px solid var(--border-subtle);
		flex-shrink: 0;
	}

	.copilot-brand {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		min-width: 0;
	}

	.copilot-icon-badge {
		width: 34px;
		height: 34px;
		border-radius: var(--radius-sm);
		background: var(--color-lime-dim);
		border: 1px solid var(--color-lime-border);
		color: var(--color-lime);
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}

	.copilot-title-group {
		min-width: 0;
	}

	.copilot-title {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-family: var(--font-sans);
		font-size: 0.875rem;
		font-weight: 700;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--text-primary);
		margin: 0;
	}

	.copilot-badge {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		padding: 0.1rem 0.45rem;
		border-radius: 999px;
		background: var(--color-lime-dim);
		border: 1px solid var(--color-lime-border);
		color: var(--color-lime);
	}

	.copilot-subtitle {
		font-size: 0.75rem;
		color: var(--text-secondary);
		margin: 0.15rem 0 0;
	}

	.copilot-header-actions {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		flex-shrink: 0;
	}

	.copilot-undo-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		padding: 0.35rem 0.65rem;
		border-radius: var(--radius-sm);
		background: rgba(245, 158, 11, 0.12);
		border: 1px solid rgba(245, 158, 11, 0.35);
		color: #fcd34d;
		font-family: var(--font-mono);
		font-size: 0.72rem;
		font-weight: 600;
		cursor: pointer;
	}

	.copilot-close-btn {
		width: 32px;
		height: 32px;
		border-radius: var(--radius-sm);
		background: transparent;
		border: 1px solid transparent;
		color: var(--text-secondary);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		transition: background 0.15s ease, color 0.15s ease;
	}

	.copilot-close-btn:hover {
		background: var(--bg-surface-active);
		color: var(--text-primary);
	}

	.copilot-body {
		padding: 1.15rem 1.25rem;
		overflow-y: auto;
		overflow-x: hidden;
		flex: 1;
		min-height: 0;
		display: flex;
		flex-direction: column;
		gap: 1rem;
	}

	.copilot-history {
		background: #0a0a0f;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-sm);
		padding: 0.75rem;
		max-height: 180px;
		overflow-y: auto;
		display: flex;
		flex-direction: column;
		gap: 0.6rem;
		font-family: var(--font-mono);
		font-size: 0.75rem;
	}

	.history-top-bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding-bottom: 0.45rem;
		border-bottom: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-size: 0.7rem;
	}

	.history-clear-btn {
		background: none;
		border: none;
		color: var(--text-secondary);
		text-decoration: underline;
		cursor: pointer;
		font-size: 0.68rem;
	}

	.history-row {
		display: flex;
		align-items: flex-start;
		gap: 0.5rem;
	}

	.history-row.is-user {
		justify-content: flex-end;
	}

	.avatar-pill {
		padding: 0.15rem 0.4rem;
		border-radius: 999px;
		font-size: 0.625rem;
		font-weight: 700;
		flex-shrink: 0;
	}

	.avatar-pill.ai {
		background: var(--color-lime-dim);
		color: var(--color-lime);
	}

	.avatar-pill.user {
		background: #252530;
		color: var(--text-secondary);
	}

	.history-bubble {
		max-width: 85%;
		padding: 0.55rem 0.75rem;
		border-radius: var(--radius-sm);
		background: #15151d;
		border: 1px solid var(--border-subtle);
		color: var(--text-primary);
		line-height: 1.45;
		white-space: pre-wrap;
	}

	.history-bubble.user-bubble {
		background: #1e1e29;
	}

	.copilot-form {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.form-label-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.copilot-label {
		font-family: var(--font-mono);
		font-size: 0.7rem;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--text-secondary);
		font-weight: 600;
	}

	.shortcut-hint {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		color: var(--text-muted);
	}

	.copilot-textarea {
		width: 100%;
		background: #08080c;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		padding: 0.75rem 0.85rem;
		color: var(--text-primary);
		font-family: var(--font-mono);
		font-size: 0.8rem;
		line-height: 1.5;
		resize: vertical;
		min-height: 82px;
	}

	.copilot-textarea:focus {
		outline: none;
		border-color: var(--color-lime);
		box-shadow: 0 0 0 2px rgba(212, 255, 0, 0.14);
	}

	.copilot-textarea::placeholder {
		color: var(--text-muted);
	}

	.form-submit-row {
		display: flex;
		justify-content: flex-end;
	}

	.copilot-generate-btn {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 0.45rem;
		padding: 0.5rem 0.95rem;
		border-radius: var(--radius-sm);
		background: var(--color-lime);
		border: 1px solid var(--color-lime);
		color: #050507;
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 700;
		cursor: pointer;
		transition: background 0.15s ease, transform 0.1s ease;
	}

	.copilot-generate-btn:hover:not(:disabled) {
		background: var(--color-lime-hover);
		transform: translateY(-1px);
	}

	.copilot-generate-btn:disabled {
		background: #23232d;
		border-color: #23232d;
		color: var(--text-muted);
		cursor: not-allowed;
	}

	.copilot-secondary-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		padding: 0.48rem 0.85rem;
		border-radius: var(--radius-sm);
		background: #1a1a24;
		border: 1px solid var(--border-medium);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.74rem;
		font-weight: 600;
		cursor: pointer;
	}

	.copilot-secondary-btn:hover:not(:disabled) {
		background: #232330;
		color: var(--text-primary);
	}

	.suggestions-block {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.suggestions-grid {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
	}

	.suggestion-chip {
		padding: 0.35rem 0.65rem;
		border-radius: var(--radius-sm);
		background: #14141d;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.72rem;
		cursor: pointer;
		text-align: left;
		transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
	}

	.suggestion-chip:hover:not(:disabled) {
		border-color: var(--color-lime-border);
		color: var(--color-lime);
		background: var(--color-lime-dim);
	}

	.copilot-error-box {
		display: flex;
		align-items: flex-start;
		gap: 0.6rem;
		padding: 0.75rem 0.9rem;
		border-radius: var(--radius-sm);
		background: rgba(239, 68, 68, 0.12);
		border: 1px solid rgba(239, 68, 68, 0.35);
		color: #fecaca;
		font-size: 0.78rem;
	}

	.err-title {
		font-family: var(--font-mono);
		font-weight: 700;
		display: block;
		margin-bottom: 0.15rem;
	}

	.err-body {
		margin: 0;
		line-height: 1.45;
	}

	.plan-review-section {
		padding-top: 0.85rem;
		border-top: 1px solid var(--border-subtle);
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
	}

	.plan-header-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 0.5rem;
	}

	.plan-intent {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		font-family: var(--font-mono);
		font-size: 0.76rem;
		font-weight: 700;
		text-transform: uppercase;
		color: var(--color-lime);
	}

	.plan-badges {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-family: var(--font-mono);
		font-size: 0.68rem;
	}

	.plan-confidence {
		padding: 0.15rem 0.45rem;
		border-radius: var(--radius-xs);
		background: #171722;
		border: 1px solid var(--border-subtle);
		color: var(--color-lime);
	}

	.plan-version {
		color: var(--text-secondary);
	}

	.plan-meta-card,
	.plan-summary-card {
		background: #13131b;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-sm);
		padding: 0.75rem;
		font-size: 0.76rem;
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}

	.meta-key {
		font-family: var(--font-mono);
		font-size: 0.66rem;
		text-transform: uppercase;
		color: var(--text-secondary);
		margin-right: 0.3rem;
	}

	.meta-sub {
		color: var(--text-secondary);
		font-size: 0.72rem;
	}

	.plan-warning-box {
		background: rgba(245, 158, 11, 0.1);
		border: 1px solid rgba(245, 158, 11, 0.35);
		border-radius: var(--radius-sm);
		padding: 0.7rem;
		font-size: 0.74rem;
		color: #fde68a;
	}

	.warning-title {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		font-family: var(--font-mono);
		font-weight: 700;
		font-size: 0.7rem;
		text-transform: uppercase;
		margin-bottom: 0.35rem;
	}

	.plan-warning-box ul {
		margin: 0;
		padding-left: 1.1rem;
	}

	.plan-summary-text {
		margin: 0;
		color: var(--text-primary);
		line-height: 1.45;
	}

	.plan-metrics-grid {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 0.5rem;
		padding-top: 0.5rem;
		border-top: 1px solid var(--border-subtle);
		font-family: var(--font-mono);
	}

	.metric-cell {
		background: #0c0c12;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 0.45rem;
		text-align: center;
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
	}

	.metric-label {
		font-size: 0.62rem;
		color: var(--text-secondary);
		text-transform: uppercase;
	}

	.metric-value {
		font-size: 0.78rem;
		font-weight: 700;
		color: var(--text-primary);
	}

	.metric-value.lime {
		color: var(--color-lime);
	}

	.plan-list-block {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}

	.plan-scroll-list {
		max-height: 150px;
		overflow-y: auto;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
	}

	.op-row,
	.diff-card {
		background: #13131b;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 0.5rem 0.65rem;
		font-family: var(--font-mono);
		font-size: 0.72rem;
	}

	.op-row {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		flex-wrap: wrap;
	}

	.op-idx {
		color: var(--text-muted);
	}

	.op-type {
		padding: 0.1rem 0.35rem;
		border-radius: 2px;
		background: #232330;
		color: var(--color-lime);
		font-size: 0.65rem;
		font-weight: 700;
		text-transform: uppercase;
	}

	.op-desc {
		color: var(--text-primary);
		flex: 1;
		min-width: 0;
	}

	.op-effect {
		color: var(--text-secondary);
		font-size: 0.68rem;
	}

	.diff-name {
		color: var(--color-lime);
		font-weight: 700;
		margin-bottom: 0.25rem;
	}

	.diff-cols {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.5rem;
		font-size: 0.68rem;
		color: var(--text-secondary);
	}

	.diff-after {
		color: var(--text-primary);
	}

	.revision-box {
		background: #13131b;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-sm);
		padding: 0.7rem;
		display: flex;
		flex-direction: column;
		gap: 0.45rem;
	}

	.revision-row {
		display: flex;
		gap: 0.5rem;
	}

	.copilot-input {
		flex: 1;
		background: #08080c;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		padding: 0.45rem 0.65rem;
		color: var(--text-primary);
		font-family: var(--font-mono);
		font-size: 0.75rem;
	}

	.copilot-input:focus {
		outline: none;
		border-color: var(--color-lime);
	}

	.copilot-footer {
		display: flex;
		align-items: center;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 0.75rem;
		padding: 0.85rem 1.25rem;
		background: #14141c;
		border-top: 1px solid var(--border-subtle);
		flex-shrink: 0;
	}

	.footer-note {
		font-family: var(--font-mono);
		font-size: 0.68rem;
		color: var(--text-muted);
	}

	.footer-actions {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		flex-wrap: wrap;
	}

	:global(.spin-icon) {
		animation: spin 0.9s linear infinite;
	}

	@keyframes spin {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	@media (max-width: 640px) {
		.copilot-header,
		.copilot-body,
		.copilot-footer {
			padding: 0.75rem 0.9rem;
		}
		.plan-metrics-grid,
		.diff-cols {
			grid-template-columns: 1fr;
		}
		.revision-row {
			flex-direction: column;
		}
	}
</style>
