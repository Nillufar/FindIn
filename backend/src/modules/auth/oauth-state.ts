import {timingSafeEqual} from 'node:crypto';

/** Compare OAuth state values without leaking a useful timing signal. */
export function statesMatch(received: string | undefined, expected: string | undefined): boolean {
    if (!received || !expected) return false;
    const receivedBuffer = Buffer.from(received);
    const expectedBuffer = Buffer.from(expected);
    return receivedBuffer.length === expectedBuffer.length && timingSafeEqual(receivedBuffer, expectedBuffer);
}
