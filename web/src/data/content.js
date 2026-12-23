import field from './field.json';

export const THRESHOLD = field.threshold;
// The page serves WebP copies of the JPEG frames field.json names (site/img/field/*.webp).
export const webp = (src) => src.replace(/\.jpg$/, '.webp');
const flagged = (t) => t.score >= field.threshold;
// Real frames, real scores from the shipped model (img/field/field.json).
export const passed = field.tiles.filter((t) => !flagged(t) && t.kind !== 'paste');
export const caught = field.tiles.filter((t) => flagged(t) && t.kind === 'paste');
const pastes = field.tiles.filter((t) => t.kind === 'paste'), others = field.tiles.filter((t) => t.kind !== 'paste');
// Spaghetti and good frames alternate round the helix.
export const helixTiles = pastes.slice(0, 9).flatMap((t, i) => [t, others[i * 3]]);
export const stats = {
  pasteFlagged: field.tiles.filter((t) => t.kind === 'paste' && flagged(t)).length,
  paste: field.tiles.filter((t) => t.kind === 'paste').length,
  goodFlagged: field.tiles.filter((t) => t.kind !== 'paste' && flagged(t)).length,
  good: field.tiles.filter((t) => t.kind !== 'paste').length,
};

export const steps = [
  ['Read the G-code', 'It reads the sliced file, so it knows where every wall and infill line of each layer goes.'],
  ['Grab a camera frame', 'As each layer prints, it takes a frame from the chamber camera, on your own network.'],
  ['Compare, layer by layer', "The frame is warped onto the bed and checked against where this layer's walls and infill should be."],
  ['Strike, then pause', 'Plastic where the G-code put none counts as a strike. Three in a row, and the print pauses.'],
];

export const HA_LINK = 'https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Faaravghub%2Fspoolwatch';

export const installs = [
  {
    id: 'ha', name: 'Home Assistant',
    lead: 'An add-on that reads the camera and layer from the Bambu Lab integration you already run.',
    code: 'Settings → Add-ons → Add-on store\n⋮ → Repositories → add\nhttps://github.com/aaravghub/spoolwatch\n\nInstall "Spoolwatch", then Start.',
  },
  {
    id: 'docker', name: 'Docker',
    lead: 'With a dashboard for your phone: cameras, history, settings, and slicing and printing your files. For any always-on Linux machine on your network.',
    code: 'git clone https://github.com/aaravghub/spoolwatch\ncd spoolwatch\n\n# this machine\'s own address\nSPOOLWATCH_HOST=192.168.1.20 docker compose up -d\n\n# then open http://192.168.1.20:8778',
  },
  {
    id: 'python', name: 'Python',
    lead: 'Straight from the source, on any computer with Python 3.10 or newer.',
    code: 'pip install numpy opencv-python-headless "paho-mqtt>=2"\ncd spoolwatch/spoolwatch\npython monitor.py --source direct \\\n  --ip 192.168.1.50 --code 12345678 \\\n  --serial 01P00A000000000 --dry-run',
  },
];

export const faq = [
  ['Which printers does it work on?', "CoreXY printers (X1, P1S, P1P, P2S, H2D) get both checks: the G-code geometry check and the learned classifier. On the A1 and A1 mini the bed moves forward and back, so the geometry check can't apply and only the classifier runs. Start those in dry-run mode."],
  ['Will it pause a good print by mistake?', 'It can. It ships in dry-run mode: it saves evidence and notifies you, and never pauses. A pause needs three bad frames in a row, and the toolhead and gantry are masked out. In our tests the classifier alone flagged frames of two good prints: a dark draped one, and a tall white one with tree supports near the end. So on CoreXY printers it only warns unless you turn on --classifier-pauses.'],
  ['Does it need the cloud or an extra computer?', "No cloud. It talks to the printer over your local network, or through the Home Assistant integration, and frames never leave your network. The printer's firmware can't run third-party code, so Spoolwatch runs on your Home Assistant box, a Docker host or any computer."],
  ['What about LAN Only and Developer Mode?', "On recent firmware, pausing from outside Bambu's apps needs LAN Only mode with Developer Mode turned on. The camera and layer readings work either way. Through Home Assistant, Spoolwatch presses the integration's pause button, so it pauses whenever the integration can."],
  ['How good is the model, really?', 'On held-out real failures from another printer it catches 99%. On Bambu frames we only had failures pasted in, and there it catches 80%. We have no real Bambu failure footage to test on yet. A timelapse of a failed print is the most useful thing you could contribute.'],
  ['What does it catch, and what not?', 'It catches spaghetti and blobs off the footprint, and a part that came loose and is now printing into air. It does not catch small layer shifts, under-extrusion or stringing.'],
  ['Does the chamber need light?', 'Yes. Keep the chamber light on while printing. Very dark filament in a dim chamber is the hardest case for both checks.'],
];
