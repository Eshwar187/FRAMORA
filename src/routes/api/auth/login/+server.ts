import { json } from '@sveltejs/kit';
import { dev } from '$app/environment';
import type { RequestHandler } from './$types';
import { callBackendApi } from '$lib/server/backend';

export const POST: RequestHandler = async ({ request, cookies }) => {
	const body = await request.json();
	const result = await callBackendApi('/api/auth/login', {
		method: 'POST',
		body: JSON.stringify({
			email: body.email,
			password: body.password
		})
	});

	if (!result.ok) {
		return json(result.data, { status: result.status });
	}

	const tokens = result.data;
	const isProd = !dev;

	// Securely persist refresh token in HttpOnly cookie
	if (tokens.refresh_token) {
		cookies.set('framora_refresh_token', tokens.refresh_token, {
			path: '/',
			httpOnly: true,
			sameSite: 'lax',
			secure: isProd,
			maxAge: body.remember_me ? 7 * 24 * 60 * 60 : 24 * 60 * 60 // 7 days or 1 day
		});
	}

	// Fetch current user profile with access token
	let user = null;
	const meResult = await callBackendApi('/api/auth/me', {
		headers: {
			Authorization: `Bearer ${tokens.access_token}`
		}
	});
	if (meResult.ok) {
		user = meResult.data;
	}

	return json({
		access_token: tokens.access_token,
		token_type: tokens.token_type,
		expires_in_seconds: tokens.expires_in_seconds,
		user
	});
};
