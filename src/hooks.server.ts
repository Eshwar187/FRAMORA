import { redirect, type Handle } from '@sveltejs/kit';

const PROTECTED_PREFIXES = ['/workspace', '/editor', '/review', '/captions', '/export', '/exports', '/media', '/ingest', '/settings', '/admin'];

export const handle: Handle = async ({ event, resolve }) => {
	const pathname = event.url.pathname;
	const isProtectedRoute = PROTECTED_PREFIXES.some(
		(prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
	);

	if (isProtectedRoute) {
		const refreshToken = event.cookies.get('framora_refresh_token');
		if (!refreshToken) {
			const redirectTarget = encodeURIComponent(pathname + event.url.search);
			throw redirect(303, `/login?redirect=${redirectTarget}`);
		}
	}

	return await resolve(event);
};
