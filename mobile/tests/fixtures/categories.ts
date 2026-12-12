import type { Category, CategoryList } from '../../src/api/types';

// A representative item from the category seed (Alembic migration 0002).
export const hikingCategory = {
  id: 'acf3dc9b-9dc2-5ba2-8515-266a6f2cdad1',
  name: 'Hiking',
  description: 'walking on nature trails, in forests and mountains',
} satisfies Category;

export const categoriesResponse = {
  status: 200,
  body: { items: [hikingCategory] } satisfies CategoryList,
} as const;
