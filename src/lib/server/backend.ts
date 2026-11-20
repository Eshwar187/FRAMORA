/**
 * FRAMORA Server-Side Backend Communication Utilities
 * Used exclusively by SvelteKit +server.ts endpoints to interact with FastAPI.
 */

const BACKEND_INTERNAL_URL =
	(typeof globalThis !== 'undefined' && (globalThis as any).process?.env?.BACKEND_INTERNAL_URL) ||
	'http://127.0.0.1:8000';

export async function callBackendApi(
	path: string,
	options: RequestInit = {}
): Promise<{ status: number; data: any; ok: boolean }> {
	const url = `${BACKEND_INTERNAL_URL}${path.startsWith('/') ? path : `/${path}`}`;
	try {
		const res = await fetch(url, {
			...options,
			headers: {
				'Content-Type': 'application/json',
				...(options.headers || {})
			}
		});

		let data: any = null;
		const contentType = res.headers.get('content-type') || '';
		if (contentType.includes('application/json')) {
			data = await res.json();
		} else {
			data = { message: await res.text() };
		}

		return {
			status: res.status,
			ok: res.ok,
			data
		};
	} catch (err: any) {
		return {
			status: 503,
			ok: false,
			data: { detail: `Backend service unavailable at ${BACKEND_INTERNAL_URL}: ${err?.message || 'Connection refused'}` }
		};
	}
}
