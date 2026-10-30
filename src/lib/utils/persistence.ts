/**
 * Reliable Project Autosave & IndexedDB Media Recovery for FRAMORA
 * 
 * Rules:
 * - Timeline arrangements, in/out points, framing, captions and metadata stored in localStorage.
 * - Media blobs stored safely in browser IndexedDB (never stringified into localStorage).
 * - Automatic debounce autosave on user edits.
 * - Seamless session restoration upon page refresh.
 */

import type {
	TimelineClip,
	TimelineTrack,
	CaptionStyleSettings,
	CaptionSegment,
	FramingSettings,
	ExportSettings,
	VideoClip
} from '$lib/types/editor';

const STORAGE_KEY = 'framora_active_project_state_v1';
const DB_NAME = 'FRAMORA_STUDIO_DB';
const DB_VERSION = 1;
const STORE_MEDIA = 'project_media';

export interface SerializedProjectState {
	version: number;
	projectName: string;
	lastSaved: number;
	currentClipId: string | null;
	currentClipMeta: {
		id: string;
		name: string;
		duration: number;
		width: number;
		height: number;
		fps: number;
		fileSize: string;
		isSample: boolean;
	} | null;
	timelineClips: TimelineClip[];
	tracks: TimelineTrack[];
	duration: number;
	currentTime: number;
	captionStyle: CaptionStyleSettings;
	captionSegments: CaptionSegment[];
	framing: FramingSettings;
	exportSettings: ExportSettings;
}

// ---------------------------------------------------------------------------
// IndexedDB Helper for Media File Blobs
// ---------------------------------------------------------------------------

function openMediaDB(): Promise<IDBDatabase> {
	return new Promise((resolve, reject) => {
		if (typeof window === 'undefined' || !window.indexedDB) {
			return reject(new Error('IndexedDB not supported in this environment'));
		}

		const request = window.indexedDB.open(DB_NAME, DB_VERSION);

		request.onupgradeneeded = (e) => {
			const db = (e.target as IDBOpenDBRequest).result;
			if (!db.objectStoreNames.contains(STORE_MEDIA)) {
				db.createObjectStore(STORE_MEDIA, { keyPath: 'id' });
			}
		};

		request.onsuccess = () => resolve(request.result);
		request.onerror = () => reject(request.error);
	});
}

export async function persistMediaBlob(id: string, file: File | Blob, name: string): Promise<boolean> {
	try {
		const db = await openMediaDB();
		return new Promise((resolve, reject) => {
			const tx = db.transaction(STORE_MEDIA, 'readwrite');
			const store = tx.objectStore(STORE_MEDIA);
			const record = {
				id,
				name,
				type: file.type,
				size: file.size,
				blob: file,
				timestamp: Date.now()
			};
			const req = store.put(record);
			req.onsuccess = () => resolve(true);
			req.onerror = () => reject(req.error);
		});
	} catch (e) {
		console.warn('Unable to persist media blob to IndexedDB:', e);
		return false;
	}
}

export async function retrieveMediaBlob(id: string): Promise<Blob | null> {
	try {
		const db = await openMediaDB();
		return new Promise((resolve, reject) => {
			const tx = db.transaction(STORE_MEDIA, 'readonly');
			const store = tx.objectStore(STORE_MEDIA);
			const req = store.get(id);
			req.onsuccess = () => {
				if (req.result && req.result.blob) {
					resolve(req.result.blob as Blob);
				} else {
					resolve(null);
				}
			};
			req.onerror = () => reject(req.error);
		});
	} catch (e) {
		console.warn('Unable to retrieve media blob from IndexedDB:', e);
		return null;
	}
}

export async function deleteMediaBlob(id: string): Promise<boolean> {
	try {
		const db = await openMediaDB();
		return new Promise((resolve, reject) => {
			const tx = db.transaction(STORE_MEDIA, 'readwrite');
			const store = tx.objectStore(STORE_MEDIA);
			const req = store.delete(id);
			req.onsuccess = () => resolve(true);
			req.onerror = () => reject(req.error);
		});
	} catch {
		return false;
	}
}

// ---------------------------------------------------------------------------
// LocalStorage Project State Management
// ---------------------------------------------------------------------------

let autosaveTimer: ReturnType<typeof setTimeout> | null = null;

export function scheduleProjectAutosave(state: SerializedProjectState, delayMs = 400) {
	if (typeof window === 'undefined') return;

	if (autosaveTimer) clearTimeout(autosaveTimer);

	autosaveTimer = setTimeout(() => {
		try {
			const payload = JSON.stringify(state);
			localStorage.setItem(STORAGE_KEY, payload);
		} catch (err) {
			console.warn('FRAMORA autosave failed:', err);
		}
	}, delayMs);
}

export function loadSerializedProject(): SerializedProjectState | null {
	if (typeof window === 'undefined') return null;
	try {
		const raw = localStorage.getItem(STORAGE_KEY);
		if (!raw) return null;
		const parsed = JSON.parse(raw) as SerializedProjectState;
		if (parsed && parsed.version === 1 && Array.isArray(parsed.timelineClips)) {
			return parsed;
		}
	} catch (err) {
		console.warn('FRAMORA failed to read saved project state:', err);
	}
	return null;
}

export function clearSerializedProject() {
	if (typeof window === 'undefined') return;
	try {
		localStorage.removeItem(STORAGE_KEY);
	} catch {
		// Ignore
	}
}
