import { describe, expect, it } from 'vitest'
import {
  EMPTY_LISTING,
  isoToIstanbul,
  istanbulToIso,
  joinStart,
  mapServerErrors,
  splitStart,
  toCreateInput,
  toUpdateInput,
  validateListing,
  type ListingFormValues,
} from '@/lib/listing-form'

const NOW = new Date('2026-12-04T09:00:00Z') // İstanbul 12:00

const VALID: ListingFormValues = {
  ...EMPTY_LISTING,
  title: 'Belgrad Ormanı yürüyüşü',
  categoryId: 'hiking-id',
  description: 'Kolay tempolu 8 km.',
  start: '2026-12-10T09:00',
  point: { lat: 41.1795, lng: 28.985 },
  address: 'Neşet Suyu girişi',
}

describe('İstanbul saati', () => {
  it('datetime-local değerini +03:00 ile gönderir, tarayıcının saat diliminden bağımsız', () => {
    expect(istanbulToIso('2026-12-10T09:00')).toBe('2026-12-10T09:00:00+03:00')
  })

  it("API'nin zamanını İstanbul saatine çevirir", () => {
    expect(isoToIstanbul('2026-12-10T09:00:00+03:00')).toBe('2026-12-10T09:00')
    expect(isoToIstanbul('2026-12-10T06:00:00Z')).toBe('2026-12-10T09:00')
  })
})

describe('validateListing', () => {
  it('geçerli formda hata yok', () => {
    expect(validateListing(VALID, NOW)).toEqual({})
  })

  it('zorunlu alanları ve sınırları denetler', () => {
    const errors = validateListing(
      {
        ...EMPTY_LISTING,
        title: 'ab',
        durationMinutes: '10',
        capacity: '1',
        costType: 'estimated',
        audience: 'one_university',
      },
      NOW,
    )
    expect(Object.keys(errors).sort()).toEqual(
      [
        'address',
        'capacity',
        'categoryId',
        'costAmount',
        'description',
        'durationMinutes',
        'point',
        'start',
        'title',
        'universityId',
      ].sort(),
    )
  })

  it('geçmiş başlangıcı reddeder (İstanbul saatiyle)', () => {
    expect(validateListing({ ...VALID, start: '2026-12-04T11:59' }, NOW).start).toBe(
      'The start time must be in the future.',
    )
    expect(validateListing({ ...VALID, start: '2026-12-04T12:01' }, NOW).start).toBeUndefined()
  })

  it('tarih ya da saat eksikse hangisinin eksik olduğunu söyler', () => {
    expect(validateListing({ ...VALID, start: '' }, NOW).start).toBe('Choose the date and time.')
    expect(validateListing({ ...VALID, start: '2026-12-10T' }, NOW).start).toBe(
      'Choose the start time.',
    )
    expect(validateListing({ ...VALID, start: 'T09:00' }, NOW).start).toBe('Choose the date.')
  })
})

describe('splitStart / joinStart', () => {
  it('başlangıcı tarih ve saat parçalarına ayırır ve geri birleştirir', () => {
    expect(splitStart('2026-12-10T09:00')).toEqual({ date: '2026-12-10', time: '09:00' })
    expect(splitStart('2026-12-10T')).toEqual({ date: '2026-12-10', time: '' })
    expect(splitStart('')).toEqual({ date: '', time: '' })
    expect(joinStart('2026-12-10', '09:00')).toBe('2026-12-10T09:00')
    expect(joinStart('', '09:00')).toBe('T09:00')
    expect(joinStart('', '')).toBe('')
  })
})

describe('toCreateInput', () => {
  it('POST /listings gövdesini kurar', () => {
    expect(
      toCreateInput({
        ...VALID,
        requirements: '  ',
        costType: 'estimated',
        costAmount: '150,5',
        audience: 'one_university',
        universityId: 'itu',
      }),
    ).toEqual({
      title: 'Belgrad Ormanı yürüyüşü',
      categoryId: 'hiking-id',
      description: 'Kolay tempolu 8 km.',
      startTime: '2026-12-10T09:00:00+03:00',
      durationMinutes: 120,
      location: { lat: 41.1795, lng: 28.985, address: 'Neşet Suyu girişi' },
      capacity: 8,
      difficulty: 'beginner',
      requirements: null,
      cost: { type: 'estimated', amountPerPerson: 150.5 },
      joinMode: 'approval_required',
      audience: 'one_university',
      restrictedUniversityId: 'itu',
    })
  })

  it('üniversite yalnızca tek üniversite kitlesinde gönderilir', () => {
    expect(toCreateInput({ ...VALID, universityId: 'itu' }).restrictedUniversityId).toBeNull()
  })
})

describe('toUpdateInput', () => {
  it('yalnızca değişen alanları gönderir', () => {
    expect(toUpdateInput(VALID, VALID)).toEqual({})
    expect(toUpdateInput(VALID, { ...VALID, capacity: '10', address: 'Bahçeköy girişi' })).toEqual({
      capacity: 10,
      location: { lat: 41.1795, lng: 28.985, address: 'Bahçeköy girişi' },
    })
  })

  it('kitle değişince üniversite de gönderilir', () => {
    expect(
      toUpdateInput(VALID, { ...VALID, audience: 'one_university', universityId: 'itu' }),
    ).toEqual({ audience: 'one_university', restrictedUniversityId: 'itu' })
  })
})

describe('mapServerErrors', () => {
  it('sunucunun alan adlarını form alanlarına eşler', () => {
    expect(
      mapServerErrors({
        startTime: 'The start time must be in the future',
        'location.address': 'Too long',
        restrictedUniversityId: 'Unknown',
        somethingElse: 'x',
      }),
    ).toEqual({
      start: 'The start time must be in the future',
      address: 'Too long',
      universityId: 'Unknown',
    })
  })
})
