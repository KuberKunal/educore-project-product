/**
 * EduCore Next.js Client - Public Endpoint Configuration
 * Keeps all private credentials strictly server-side.
 */

export function getBackendUrl(): string {
  if (typeof window !== 'undefined') {
    // Always route browser requests through Next.js same-origin proxy unless explicitly overridden.
    return process.env.NEXT_PUBLIC_DIRECT_API === 'true'
      ? process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'
      : '';
  }
  return process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';
}

/**
 * Exact 2-decimal subtraction using integer minor units (avoids IEEE-754 rounding drift).
 */
export function subtractMoneyStrings(totalStr: string | number, paidStr: string | number): string {
  const toMinor = (val: string | number): number => {
    const num = Number(val || 0);
    return Number.isFinite(num) ? Math.round(num * 100) : 0;
  };
  const diff = Math.max(0, toMinor(totalStr) - toMinor(paidStr));
  return (diff / 100).toFixed(2);
}
