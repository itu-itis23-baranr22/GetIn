// Vitest ortak kurulumu: jest-dom eşleştiricileri (toBeInTheDocument vb.)
// ve her testten sonra render edilen bileşenlerin temizlenmesi.
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

afterEach(() => {
  cleanup()
})
