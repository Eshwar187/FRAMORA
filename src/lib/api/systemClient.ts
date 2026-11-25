import type { SystemCapabilities } from '$lib/types/system';
import { API_BASE_URL } from '$lib/config/api';

const API_BASE = API_BASE_URL;

export async function fetchSystemCapabilities(): Promise<SystemCapabilities | null> {
	try {
		const controller = new AbortController();
		const timeoutId = setTimeout(() => controller.abort(), 2500);

		const res = await fetch(`${API_BASE}/api/system/capabilities`, {
			signal: controller.signal
		});
		clearTimeout(timeoutId);

		if (!res.ok) {
			throw new Error(`System API error: ${res.statusText}`);
		}

		return await res.json();
	} catch {
		return null;
	}
}

export async function refreshSystemCapabilities(): Promise<SystemCapabilities | null> {
	try {
		const controller = new AbortController();
		const timeoutId = setTimeout(() => controller.abort(), 3500);

		const res = await fetch(`${API_BASE}/api/system/capabilities/refresh`, {
			method: 'POST',
			signal: controller.signal
		});
		clearTimeout(timeoutId);

		if (!res.ok) {
			throw new Error(`System API refresh error: ${res.statusText}`);
		}

		return await res.json();
	} catch {
		return null;
	}
}
