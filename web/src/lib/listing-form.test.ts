import { describe, expect, it } from 'vitest'
import type { ListingDraft } from '@/lib/listings-api'
import {
  draftFilledCount,
  draftNotes,
  draftToFormValues,
  EMPTY_LISTING,
  isoToIstanbul,
  istanbulToIso,
  joinStart,
  mapServerErrors,
  minParticipantsLocked,
  overwrittenFields,
  splitStart,
  toCreateInput,
  toFormValues,
  toUpdateInput,
  validateListing,
  type ListingFormValues,
  type MinParticipantsRules,
} from '@/lib/listing-form'
import { listing } from '@/test/listings'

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

  it('ondalıklı süre ve kapasitede tam sayı gerektiğini söyler', () => {
    expect(validateListing({ ...VALID, durationMinutes: '30.5' }, NOW).durationMinutes).toBe(
      'Duration must be a whole number of minutes (15–1440).',
    )
    expect(validateListing({ ...VALID, durationMinutes: '30,5' }, NOW).durationMinutes).toBe(
      'Duration must be a whole number of minutes (15–1440).',
    )
    expect(validateListing({ ...VALID, capacity: '4.5' }, NOW).capacity).toBe(
      'Capacity must be a whole number of people (2–100, including you).',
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

describe('toFormValues', () => {
  it('regresyon: club_members kitlesini korur (herkese açmaz)', () => {
    const club = { id: 'club-1', name: 'ITU Outdoor Club', logoUrl: null }
    expect(toFormValues(listing({ club, audience: 'club_members' }))).toMatchObject({
      audience: 'club_members',
      clubId: 'club-1',
    })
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

// Backend US-27 testlerindeki örnekler (tests/backend/listing_ai/test_us27_scenarios.py).
const FULL_DRAFT: ListingDraft = {
  title: 'Belgrad Forest hike',
  categoryId: 'hiking-id',
  description: 'Saturday 9am hike in Belgrad Forest, 6 people, free',
  startDate: '2026-12-12',
  startTimeOfDay: '09:00',
  startTime: '2026-12-12T09:00:00+03:00',
  durationMinutes: 180,
  locationQuery: 'Belgrad Forest',
  capacity: 6,
  difficulty: 'intermediate',
  cost: { type: 'free', amountPerPerson: null, currency: null },
  unfilledFields: [],
}

const EMPTY_DRAFT: ListingDraft = {
  title: null,
  categoryId: null,
  description: null,
  startDate: null,
  startTimeOfDay: null,
  startTime: null,
  durationMinutes: null,
  locationQuery: null,
  capacity: null,
  difficulty: null,
  cost: null,
  unfilledFields: [
    'title',
    'categoryId',
    'description',
    'startDate',
    'startTimeOfDay',
    'startTime',
    'durationMinutes',
    'locationQuery',
    'capacity',
    'difficulty',
    'cost',
  ],
}

describe('draftToFormValues (US-27)', () => {
  it('US-27-S1: tam taslak formun ilgili alanlarını doldurur, noktaya dokunmaz', () => {
    const current = { ...EMPTY_LISTING, point: { lat: 41, lng: 29 } }

    expect(draftToFormValues(FULL_DRAFT, current)).toEqual({
      ...current,
      title: 'Belgrad Forest hike',
      categoryId: 'hiking-id',
      description: 'Saturday 9am hike in Belgrad Forest, 6 people, free',
      start: '2026-12-12T09:00',
      durationMinutes: '180',
      capacity: '6',
      difficulty: 'intermediate',
      costType: 'free',
      costAmount: '',
      address: 'Belgrad Forest',
    })
    expect(draftFilledCount(FULL_DRAFT)).toBe(9)
  })

  it('başlangıç İstanbul saatine çevrilir, tarayıcının saat diliminden bağımsız', () => {
    const draft = { ...FULL_DRAFT, startTime: '2026-12-12T06:00:00Z' }
    expect(draftToFormValues(draft, EMPTY_LISTING).start).toBe('2026-12-12T09:00')
  })

  it('US-27-S6: yalnızca tarih belliyse tarih yazılır, saat kullanıcıya kalır ve uyarı verilir', () => {
    const draft: ListingDraft = {
      ...EMPTY_DRAFT,
      title: 'Belgrad Forest hike',
      startDate: '2026-12-12',
      unfilledFields: EMPTY_DRAFT.unfilledFields.filter((f) => f !== 'title' && f !== 'startDate'),
    }

    expect(draftToFormValues(draft, EMPTY_LISTING).start).toBe('2026-12-12T')
    // Kullanıcının önceden seçtiği saat korunur.
    expect(draftToFormValues(draft, { ...EMPTY_LISTING, start: '2026-12-01T18:30' }).start).toBe(
      '2026-12-12T18:30',
    )
    expect(draftNotes(draft).start).toBe(
      'Your description gives the date but not the time. Choose the start time.',
    )
  })

  it('US-27-S2: yalnızca saat belliyse saat yazılır ve tarih istenir', () => {
    const draft = { ...EMPTY_DRAFT, startTimeOfDay: '09:00' }

    expect(draftToFormValues(draft, EMPTY_LISTING).start).toBe('T09:00')
    expect(draftNotes(draft).start).toBe(
      'Your description gives the time but not the date. Choose the date.',
    )
  })

  it('null alanlar mevcut değerleri değiştirmez', () => {
    const current: ListingFormValues = {
      ...VALID,
      capacity: '12',
      costType: 'estimated',
      costAmount: '50',
    }

    expect(draftToFormValues(EMPTY_DRAFT, current)).toEqual(current)
    expect(draftFilledCount(EMPTY_DRAFT)).toBe(0)
  })

  it('ücret: ücretsiz tutarı temizler, tahmini ücret tutarı yazar', () => {
    const current = { ...EMPTY_LISTING, costType: 'estimated' as const, costAmount: '75' }
    expect(draftToFormValues(FULL_DRAFT, current)).toMatchObject({
      costType: 'free',
      costAmount: '',
    })

    const paid = {
      ...FULL_DRAFT,
      cost: { type: 'estimated' as const, amountPerPerson: 150.5, currency: 'TRY' as const },
    }
    expect(draftToFormValues(paid, EMPTY_LISTING)).toMatchObject({
      costType: 'estimated',
      costAmount: '150.5',
    })
    // Tutarı belli olmayan tahmini ücrette mevcut tutar kalır.
    const noAmount = { ...paid, cost: { ...paid.cost, amountPerPerson: null } }
    expect(draftToFormValues(noAmount, current)).toMatchObject({
      costType: 'estimated',
      costAmount: '75',
    })
  })

  it('yer adı koordinat değildir: açıklama alanına yazılır ve haritadan nokta istenir', () => {
    const values = draftToFormValues(FULL_DRAFT, EMPTY_LISTING)

    expect(values.address).toBe('Belgrad Forest')
    expect(values.point).toBeNull()
    expect(draftNotes(FULL_DRAFT)).toEqual({ point: 'Pick the exact point on the map.' })
  })

  it('US-27-S5: doldurulamayan alanlar formdaki alanlarıyla işaretlenir', () => {
    const draft: ListingDraft = {
      ...FULL_DRAFT,
      capacity: null,
      categoryId: null,
      unfilledFields: ['capacity', 'categoryId'],
    }

    expect(draftNotes(draft)).toEqual({
      capacity: 'Not found in your description. Check this value.',
      categoryId: 'Not found in your description. Fill it in.',
      point: 'Pick the exact point on the map.',
    })
  })
})

describe('overwrittenFields', () => {
  it('yalnızca kullanıcının değiştirdiği ve farklı bir değer alacak alanları döner', () => {
    const current = { ...EMPTY_LISTING, title: 'My walk', capacity: '6', requirements: 'Boots' }
    const next = draftToFormValues(FULL_DRAFT, current)

    // Kapasite zaten 6, gereksinimler taslakta yok: yalnızca başlık değişir.
    expect(overwrittenFields(current, next)).toEqual(['title'])
    expect(
      overwrittenFields(EMPTY_LISTING, draftToFormValues(FULL_DRAFT, EMPTY_LISTING)),
    ).toEqual([])
  })

  it('yalnızca tarih girilmişken taslak yalnızca saati verirse üzerine yazma sayılmaz', () => {
    const current = { ...EMPTY_LISTING, start: '2027-01-10T' }
    const timeOnly = { ...EMPTY_DRAFT, startTimeOfDay: '09:00' }
    const next = draftToFormValues(timeOnly, current)

    expect(next.start).toBe('2027-01-10T09:00')
    expect(overwrittenFields(current, next)).toEqual([])
  })

  it('yalnızca saat girilmişken taslak aynı saatle tarihi verirse üzerine yazma sayılmaz', () => {
    const current = { ...EMPTY_LISTING, start: 'T09:00' }
    const draft = {
      ...EMPTY_DRAFT,
      startDate: '2027-01-09',
      startTimeOfDay: '09:00',
      startTime: '2027-01-09T09:00:00+03:00',
    }
    const next = draftToFormValues(draft, current)

    expect(next.start).toBe('2027-01-09T09:00')
    expect(overwrittenFields(current, next)).toEqual([])
  })

  it('kullanıcının girdiği tarih ya da saat başka bir değerle değişirse üzerine yazma sayılır', () => {
    const dateOnly = { ...EMPTY_LISTING, start: '2027-01-10T' }
    const otherDate = draftToFormValues({ ...EMPTY_DRAFT, startDate: '2027-01-09' }, dateOnly)
    expect(overwrittenFields(dateOnly, otherDate)).toEqual(['start'])

    const full = { ...EMPTY_LISTING, start: '2027-01-10T18:00' }
    const otherTime = draftToFormValues({ ...EMPTY_DRAFT, startTimeOfDay: '09:00' }, full)
    expect(overwrittenFields(full, otherTime)).toEqual(['start'])
  })
})

describe('en az katılımcı (#171)', () => {
  const HOUR = 60 * 60 * 1000
  // VALID'in başlangıcı İstanbul 2026-12-10 09:00 = 06:00Z.
  const START = new Date('2026-12-10T06:00:00Z').getTime()
  const at = (ms: number) => new Date(ms)
  const minimum = (value: string) => ({ ...VALID, minParticipants: value })
  const error = (values: ListingFormValues, now = NOW, rules?: MinParticipantsRules) =>
    validateListing(values, now, rules).minParticipants

  it('boş bırakılırsa hata yok ve oluştururken gönderilmez', () => {
    expect(error(minimum(''))).toBeUndefined()
    expect(error(minimum('   '))).toBeUndefined()
    expect(toCreateInput(minimum(''))).not.toHaveProperty('minParticipants')
    expect(toCreateInput(minimum(' 4 ')).minParticipants).toBe(4)
  })

  it('sınırlar: en az 2, en çok kapasite, tam sayı', () => {
    expect(error(minimum('1'))).toBe('Minimum must be 2–100 people, including you.')
    expect(error(minimum('2'))).toBeUndefined()
    expect(error(minimum('8'))).toBeUndefined() // kapasite 8
    expect(error(minimum('9'))).toBe(
      'The minimum number of participants cannot be higher than the capacity.',
    )
    expect(error({ ...minimum('11'), capacity: '12' })).toBeUndefined()
    expect(error(minimum('2.5'))).toBe(
      'Minimum must be a whole number of people (2–100, including you).',
    )
    expect(error(minimum('abc'))).toBe('Minimum must be 2–100 people, including you.')
  })

  it('oluştururken başlangıca 3 saatten az kala konamaz', () => {
    const tooLate =
      'The minimum number of participants cannot be set or changed less than 3 hours before the start.'
    expect(error(minimum('4'), at(START - 3 * HOUR))).toBeUndefined()
    expect(error(minimum('4'), at(START - 3 * HOUR + 1))).toBe(tooLate)
    expect(error(minimum(''), at(START - HOUR))).toBeUndefined()
  })

  describe('düzenleme kuralları', () => {
    const rules = (overrides: Partial<MinParticipantsRules> = {}): MinParticipantsRules => ({
      initial: 6,
      initialStart: '2026-12-10T09:00:00+03:00',
      someoneJoined: true,
      ...overrides,
    })
    const tooLate =
      'The minimum number of participants cannot be set or changed less than 3 hours before the start.'
    const raised =
      'The minimum number of participants cannot be raised after someone has joined. You can still lower it.'

    it('biri katıldıktan sonra yükseltilemez, düşürülebilir', () => {
      expect(error(minimum('7'), NOW, rules())).toBe(raised)
      expect(error(minimum('4'), NOW, rules())).toBeUndefined()
      expect(error(minimum('6'), NOW, rules())).toBeUndefined()
      // Kuralı olmayan ilana sonradan koymak da yükseltmektir.
      expect(error(minimum('3'), NOW, rules({ initial: null }))).toBe(raised)
      // Kimse katılmadıysa yükseltilebilir.
      expect(error(minimum('7'), NOW, rules({ someoneJoined: false }))).toBeUndefined()
    })

    it('başlangıca 3 saatten az kala değiştirilemez; değişmeyen değer sorun değil', () => {
      const late = at(START - 2 * HOUR)
      expect(minParticipantsLocked(rules(), late)).toBe(true)
      expect(minParticipantsLocked(rules(), at(START - 3 * HOUR))).toBe(false)
      expect(error(minimum('6'), late, rules())).toBeUndefined()
      expect(error(minimum('4'), late, rules())).toBe(tooLate)
      expect(error(minimum(''), late, rules())).toBe(tooLate)
    })

    it('başlangıç yaklaştırılırsa yeni başlangıca da bakılır', () => {
      // Yeni başlangıç 12-04 14:00 İstanbul, NOW 12:00: 2 saat kaldı.
      expect(error({ ...minimum('4'), start: '2026-12-04T14:00' }, NOW, rules())).toBe(tooLate)
    })

    it('değişmezse gönderilmez; boşaltılırsa null gönderilir', () => {
      const initial = minimum('6')
      expect(toUpdateInput(initial, { ...initial, title: 'Yeni başlık' })).not.toHaveProperty(
        'minParticipants',
      )
      expect(toUpdateInput(initial, minimum('4')).minParticipants).toBe(4)
      expect(toUpdateInput(initial, minimum('')).minParticipants).toBeNull()
      expect(toUpdateInput(minimum(''), minimum('5')).minParticipants).toBe(5)
    })
  })

  it('kayıtlı değer forma, sunucu hatası alana gelir', () => {
    expect(toFormValues(listing({ minParticipants: 5 })).minParticipants).toBe('5')
    expect(toFormValues(listing()).minParticipants).toBe('')
    expect(mapServerErrors({ minParticipants: 'Too late.' })).toEqual({ minParticipants: 'Too late.' })
  })
})
