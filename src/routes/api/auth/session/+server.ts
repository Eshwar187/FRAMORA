import { json } from '@sveltejs/kit';
import { dev } from '$app/environment';
import type { RequestHandler } from './$types';
import { callBackendApi } from '$lib/server/backend';

export const GET: RequestHandler = async ({ cookies }) => {
	const refreshToken = cookies.get('framora_refresh_token');

	if (!refreshToken) {
		return json({ user: null, access_token: null });
	}

	// Exchange refresh token for fresh access token
	const refreshResult = await callBackendApi('/api/auth/refresh', {
		method: 'POST',
		body: JSON.stringify({ refresh_token: refreshToken })
	});

	if (!refreshResult.ok) {
		if (refreshResult.status === 401 || refreshResult.status === 403) {
			cookies.delete('framora_refresh_token', { path: '/' });
		}
		return json({ user: null, access_token: null });
	}

	const newTokens = refreshResult.data;
	const isProd = !dev;

	// Update rotated refresh cookie
	if (newTokens.refresh_token) {
		cookies.set('framora_refresh_token', newTokens.refresh_token, {
			path: '/',
			httpOnly: true,
			sameSite: 'lax',
			secure: isProd,
			maxAge: 7 * 24 * 60 * 60
		});
	}

	// Retrieve user profile
	const meResult = await callBackendApi('/api/auth/me', {
		headers: {
			Authorization: `Bearer ${newTokens.access_token}`
		}
	});

	if (!meResult.ok) {
		return json({ user: null, access_token: null });
	}

	return json({
		user: meResult.data,
		access_token: newTokens.access_token
	});
};
