import { json } from '@sveltejs/kit';
import { dev } from '$app/environment';
import type { RequestHandler } from './$types';
import { callBackendApi } from '$lib/server/backend';

export const POST: RequestHandler = async ({ request, cookies }) => {
	let refreshToken = cookies.get('framora_refresh_token');

	if (!refreshToken) {
		try {
			const body = await request.json();
			if (body && body.refresh_token) {
				refreshToken = body.refresh_token;
			}
		} catch {
			// Body empty or not JSON
		}
	}

	if (!refreshToken) {
		return json({ detail: 'No active refresh token found.' }, { status: 401 });
	}

	const result = await callBackendApi('/api/auth/refresh', {
		method: 'POST',
		body: JSON.stringify({ refresh_token: refreshToken })
	});

	if (!result.ok) {
		if (result.status === 401 || result.status === 403) {
			cookies.delete('framora_refresh_token', { path: '/' });
		}
		return json(result.data, { status: result.status });
	}

	const newTokens = result.data;
	const isProd = !dev;

	// Rotate HttpOnly cookie to newly issued single-use refresh token
	if (newTokens.refresh_token) {
		cookies.set('framora_refresh_token', newTokens.refresh_token, {
			path: '/',
			httpOnly: true,
			sameSite: 'lax',
			secure: isProd,
			maxAge: 7 * 24 * 60 * 60
		});
	}

	return json({
		access_token: newTokens.access_token,
		token_type: newTokens.token_type,
		expires_in_seconds: newTokens.expires_in_seconds
	});
};
