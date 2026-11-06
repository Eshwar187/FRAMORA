import type { TourStep, TourConfig, BotMood } from '$lib/types/tour';

const EDITOR_TOUR_STEPS: TourStep[] = [
	{
		id: 'media-bin',
		title: '1. Import or Select Your Footage',
		description: 'Drop any video file (MP4, MOV, ProRes, WebM) here, or pick one of our pre-loaded studio master reels. Switch to "Viral Hooks" to jump straight into AI-scored highlights.',
		targetSelector: '[data-tour="media-bin"]',
		placement: 'right',
		botMood: 'welcome',
		actionHint: 'Click any reel to load it into the player.'
	},
	{
		id: 'video-preview',
		title: '2. Live Video Canvas & Auto-Captions',
		description: 'This is your central editing stage. It crops landscape footage into a 9:16 vertical short, tracks the active speaker, and displays word-by-word karaoke captions in real time.',
		targetSelector: '[data-tour="video-preview"]',
		placement: 'left',
		botMood: 'guiding',
		actionHint: 'Click to play/pause, or drag the frame to adjust the camera.'
	},
	{
		id: 'aspect-toggles',
		title: '3. Instant Social Aspect Ratios',
		description: 'Easily switch formats between 9:16 (TikTok, Instagram Reels, YouTube Shorts), 16:9 (Wide Cinema), or 1:1 (Square Feeds).',
		targetSelector: '[data-tour="aspect-toggles"]',
		placement: 'bottom',
		botMood: 'tip',
		actionHint: 'Try clicking 9:16 or 16:9 to see the canvas adapt.'
	},
	{
		id: 'timeline',
		title: '4. Frame-Accurate Timeline & Waveforms',
		description: 'Scrub through your video with the draggable lime playhead. Notice the three dedicated tracks: Video thumbnails (V1), Real Audio Waveforms (A1), and Interactive Caption blocks (CC).',
		targetSelector: '[data-tour="timeline"]',
		placement: 'top',
		botMood: 'guiding',
		actionHint: 'Tip: Press Space to play/pause, or click any subtitle block to jump there.'
	},
	{
		id: 'inspector',
		title: '5. Styling & Camera Framing Inspector',
		description: 'Customize caption typography, pick your favorite highlight colors (Acid Lime, Cyber Cyan, Gold), adjust font sizes, change animation presets (Karaoke, Spring, Box), and fine-tune speaker pan.',
		targetSelector: '[data-tour="inspector"]',
		placement: 'left',
		botMood: 'highlight',
		actionHint: 'Switch between Framing, Captions, Audio, and Export tabs.'
	},
	{
		id: 'export-btn',
		title: '6. High-Speed Cloud Export',
		description: 'Once your short looks great, click Export! Our GPU acceleration burns in vector captions and produces ready-to-publish MP4 files in seconds with zero watermarks.',
		targetSelector: '[data-tour="export-btn"]',
		placement: 'bottom',
		botMood: 'success',
		actionHint: 'You are ready to create! Click Finish Tour to start.'
	}
];

class TourState {
	isActive = $state<boolean>(false);
	currentStepIndex = $state<number>(0);
	tourConfig = $state<TourConfig>({
		id: 'editor-overview',
		name: 'FRAMORA Studio Walkthrough',
		steps: EDITOR_TOUR_STEPS
	});
	targetRect = $state<DOMRect | null>(null);
	botMood = $state<BotMood>('welcome');
	hasSeenTour = $state<boolean>(false);

	get currentStep(): TourStep | null {
		if (!this.isActive) return null;
		return this.tourConfig.steps[this.currentStepIndex] || null;
	}

	get totalSteps(): number {
		return this.tourConfig.steps.length;
	}

	get progressPercent(): number {
		if (this.totalSteps === 0) return 0;
		return Math.round(((this.currentStepIndex + 1) / this.totalSteps) * 100);
	}

	init() {
		if (typeof window !== 'undefined') {
			this.hasSeenTour = localStorage.getItem('framora_tour_completed') === 'true';
		}
	}

	startTour(stepIndex = 0) {
		this.isActive = true;
		this.currentStepIndex = stepIndex;
		this.resetWindowScroll();
		this.updateTargetRect();
	}

	nextStep() {
		if (this.currentStepIndex < this.totalSteps - 1) {
			this.currentStepIndex++;
			this.resetWindowScroll();
			this.updateTargetRect();
		} else {
			this.completeTour();
		}
	}

	prevStep() {
		if (this.currentStepIndex > 0) {
			this.currentStepIndex--;
			this.resetWindowScroll();
			this.updateTargetRect();
		}
	}

	skipTour() {
		this.isActive = false;
		this.targetRect = null;
		this.resetWindowScroll();
		if (typeof window !== 'undefined') {
			localStorage.setItem('framora_tour_completed', 'true');
			this.hasSeenTour = true;
		}
	}

	completeTour() {
		this.isActive = false;
		this.targetRect = null;
		this.resetWindowScroll();
		if (typeof window !== 'undefined') {
			localStorage.setItem('framora_tour_completed', 'true');
			this.hasSeenTour = true;
		}
	}

	resetWindowScroll() {
		if (typeof window !== 'undefined') {
			window.scrollTo(0, 0);
			if (document.documentElement) {
				document.documentElement.scrollLeft = 0;
				document.documentElement.scrollTop = 0;
			}
			if (document.body) {
				document.body.scrollLeft = 0;
				document.body.scrollTop = 0;
			}
		}
	}

	updateTargetRect() {
		if (typeof window === 'undefined') return;
		this.resetWindowScroll();
		const step = this.currentStep;
		if (!step) {
			this.targetRect = null;
			return;
		}

		// Small delay to ensure DOM and drawer animations have settled
		setTimeout(() => {
			this.resetWindowScroll();
			const el = document.querySelector(step.targetSelector);
			if (el) {
				const rect = el.getBoundingClientRect();
				this.targetRect = rect;
				this.botMood = step.botMood || 'guiding';
			} else {
				this.targetRect = null;
			}
		}, 60);
	}
}

export const tour = new TourState();
