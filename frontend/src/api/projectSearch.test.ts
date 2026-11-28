import {describe, expect, it} from 'vitest';
import {buildSearchParams} from './projectSearch';

describe('buildSearchParams', () => {
    it('serializes filters into query params', () => {
        const params = buildSearchParams({
            kind: 'PROJECT',
            q: 'campus',
            tags: ['react', 'typescript'],
            fieldOfStudy: 'Computer Science',
            maxWeeklyHours: 10,
            sourceType: 'OPEN_SOURCE',
            timeline: 'MEDIUM',
            limit: 20,
            offset: 40,
        });

        expect(params.get('kind')).toBe('PROJECT');
        expect(params.get('q')).toBe('campus');
        expect(params.getAll('tags')).toEqual(['react', 'typescript']);
        expect(params.get('fieldOfStudy')).toBe('Computer Science');
        expect(params.get('maxWeeklyHours')).toBe('10');
        expect(params.get('sourceType')).toBe('OPEN_SOURCE');
        expect(params.get('timeline')).toBe('MEDIUM');
        expect(params.get('limit')).toBe('20');
        expect(params.get('offset')).toBe('40');
    });

    it('omits empty optional filters', () => {
        const params = buildSearchParams({
            tags: [],
            limit: 20,
            offset: 0,
        });

        expect(params.get('kind')).toBeNull();
        expect(params.get('q')).toBeNull();
        expect(params.getAll('tags')).toEqual([]);
        expect(params.get('limit')).toBe('20');
        expect(params.get('offset')).toBe('0');
    });
});
