import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen, testRouter } from 'expo-router/testing-library';

// İlk render tüm rotaları yükler; yavaş makinelerde 5 sn'lik varsayılanı aşabiliyor.
jest.setTimeout(30_000);

const destinations = [
  ['Discover', '/', 'Find activities to join near you.'],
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

it('shows the native back icon without a route-group title and returns to My Activities', async () => {
  const app = await renderRouter('./src/app', { initialUrl: '/my-activities' });
  await testRouter.push('/privacy');
  const header = app.container.queryAll((node) =>
    node.type === 'RNSScreenStackHeaderConfig' && node.props.title === 'Privacy notice',
  )[0];
  expect(header).toBeDefined();
  expect(header.props.backButtonDisplayMode === 'minimal' || header.props.backTitleVisible === false).toBe(true);
  expect(
    screen.getByText(
      'Moderators can read the messages of an activity board while they review a report or flagged content from that board.',
    ),
  ).toBeVisible();
  await testRouter.back('/my-activities');
  expect(screen.getByRole('tab', { name: 'My Activities', selected: true })).toBeVisible();
});
