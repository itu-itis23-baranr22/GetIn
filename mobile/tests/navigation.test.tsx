import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';

const destinations = [
  ['Discover', '/', 'Explore nearby activities here soon.'],
  ['My Activities', '/my-activities', 'Sign in on the Profile tab to see the activities you organize or join.'],
  ['Notifications', '/notifications', 'Sign in on the Profile tab to see updates about your activities.'],
  ['Profile', '/profile', 'Email'],
] as const;

it('opens Discover with four accessible tabs', async () => {
  await renderRouter('./src/app');
  expect(screen).toHavePathname('/');
  expect(screen.getByRole('header', { name: 'Discover' })).toBeVisible();
  expect(screen.getAllByRole('tab')).toHaveLength(4);
});

it('switches screens through the tab bar and returns to Discover', async () => {
  await renderRouter('./src/app');
  for (const [label, path, description] of [...destinations.slice(1), destinations[0]]) {
    await fireEvent.press(screen.getByRole('tab', { name: label }));
    expect(screen).toHavePathname(path);
    expect(screen.getByRole('tab', { name: label, selected: true })).toBeVisible();
    expect(screen.getAllByRole('tab', { selected: false })).toHaveLength(3);
    expect(screen.getByRole('header', { name: label })).toBeVisible();
    expect(screen.getByText(description)).toBeVisible();
  }
});

it.each(destinations)('opens %s directly and marks its tab as selected', async (label, path, description) => {
  await renderRouter('./src/app', { initialUrl: path });
  expect(screen).toHavePathname(path);
  expect(screen.getByRole('tab', { name: label, selected: true })).toBeVisible();
  expect(screen.getByRole('header', { name: label })).toBeVisible();
  expect(screen.getByText(description)).toBeVisible();
});
