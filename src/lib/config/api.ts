/**
 * FRAMORA Centralized Frontend API & WebSocket Configuration
 * Uses SvelteKit's $env/dynamic/public for runtime PUBLIC_API_URL support
 * with @sveltejs/adapter-node, preserving local localhost:8000 development.
 */

import { dev } from '$app/environment';
import { env } from '$env/dynamic/public';

export const DEFAULT_DEV_API_URL = 'http://localhost:8000';
export const DEFAULT_PROD_API_URL = 'https://framora-api.onrender.com';

function normalizeBaseUrl(url: string): string {
	return url.trim().replace(/\/+$/, '');
}

export function resolvePublicApiUrl(): string {
	const configured = env.PUBLIC_API_URL?.trim();
	if (configured) {
		return normalizeBaseUrl(configured);
	}
	if (dev) {
		return DEFAULT_DEV_API_URL;
	}
	if (
		typeof window !== 'undefined' &&
		(window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')
	) {
		return DEFAULT_DEV_API_URL;
	}
	return DEFAULT_PROD_API_URL;
}

export function deriveWsUrl(httpBaseUrl: string): string {
	const clean = normalizeBaseUrl(httpBaseUrl);
	if (clean.startsWith('https://')) {
		return `wss://${clean.slice('https://'.length)}`;
	}
	if (clean.startsWith('http://')) {
		return `ws://${clean.slice('http://'.length)}`;
	}
	return clean;
}

export const API_BASE_URL = resolvePublicApiUrl();
export const WS_BASE_URL = deriveWsUrl(API_BASE_URL);

export function buildBackendUrl(path: string): string {
	if (!path) return API_BASE_URL;
	if (path.startsWith('http://') || path.startsWith('https://')) {
		return path;
	}
	return `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
}
