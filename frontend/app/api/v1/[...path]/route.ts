import { NextRequest, NextResponse } from 'next/server';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

function getUpstreamBaseUrl(): string {
  return (
    process.env.API_URL ||
    process.env.NEXT_PUBLIC_API_URL ||
    'http://127.0.0.1:8000'
  ).replace(/\/+$/, '');
}

async function proxyRequest(
  request: NextRequest,
  context: { params: { path: string[] } }
): Promise<NextResponse> {
  const pathSegments = context.params.path || [];
  const targetPath = `/api/v1/${pathSegments.join('/')}`;
  const search = request.nextUrl.search || '';
  const targetUrl = `${getUpstreamBaseUrl()}${targetPath}${search}`;

  const forwardHeaders = new Headers();
  const forwardable = [
    'authorization',
    'content-type',
    'cookie',
    'x-school-tenant',
    'x-api-key',
    'x-request-id',
    'accept',
  ];
  for (const key of forwardable) {
    const val = request.headers.get(key);
    if (val) {
      forwardHeaders.set(key, val);
    }
  }
  const host = request.headers.get('host');
  if (host) {
    forwardHeaders.set('x-forwarded-host', host);
  }

  const method = request.method.toUpperCase();
  const hasBody = !['GET', 'HEAD'].includes(method);
  const body = hasBody ? await request.arrayBuffer() : undefined;

  try {
    const upstream = await fetch(targetUrl, {
      method,
      headers: forwardHeaders,
      body: body && body.byteLength > 0 ? body : undefined,
      redirect: 'manual',
    });

    const responseHeaders = new Headers();
    const copyBack = [
      'content-type',
      'content-disposition',
      'x-total-count',
      'x-request-id',
      'cache-control',
    ];
    for (const key of copyBack) {
      const val = upstream.headers.get(key);
      if (val) {
        responseHeaders.set(key, val);
      }
    }

    // Preserve multiple Set-Cookie headers cleanly
    const anyHeaders = upstream.headers as unknown as { getSetCookie?: () => string[] };
    const setCookies =
      typeof anyHeaders.getSetCookie === 'function'
        ? anyHeaders.getSetCookie()
        : upstream.headers.get('set-cookie')
        ? [upstream.headers.get('set-cookie') as string]
        : [];
    for (const cookie of setCookies) {
      responseHeaders.append('set-cookie', cookie);
    }

    return new NextResponse(upstream.body, {
      status: upstream.status,
      headers: responseHeaders,
    });
  } catch {
    return NextResponse.json(
      { detail: 'Backend API service is unreachable.' },
      { status: 502 }
    );
  }
}

export const GET = proxyRequest;
export const POST = proxyRequest;
export const PUT = proxyRequest;
export const PATCH = proxyRequest;
export const DELETE = proxyRequest;
