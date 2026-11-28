import {describe, expect, it} from 'vitest';
import {joinVerb, membershipVerb, splitList, timeAgo} from './labels';

describe('labels helpers', () => {
    it('picks Works at / Member of based on organization type', () => {
        expect(membershipVerb('COMPANY', true)).toBe('Works at');
        expect(membershipVerb('COMPANY', false)).toBe('Worked at');
        expect(membershipVerb('CLUB', true)).toBe('Member of');
        expect(membershipVerb('SCHOOL', false)).toBe('Was a member of');
    });

    it('uses Apply for jobs and Request to join otherwise', () => {
        expect(joinVerb('JOB')).toBe('Apply');
        expect(joinVerb('PROJECT')).toBe('Request to join');
        expect(joinVerb('COLLABORATION')).toBe('Request to join');
    });

    it('splits comma lists and formats relative times', () => {
        expect(splitList(' React, TypeScript , ')).toEqual(['React', 'TypeScript']);
        const now = Date.parse('2026-01-10T12:00:00.000Z');
        expect(timeAgo('2026-01-10T11:00:00.000Z', now)).toBe('1 hour ago');
        expect(timeAgo('2026-01-10T12:00:00.000Z', now)).toBe('just now');
    });
});
