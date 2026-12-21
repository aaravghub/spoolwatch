import { hydrateRoot, createRoot } from 'react-dom/client';
import App from './App.jsx';
import './styles.css';

const root = document.getElementById('root');
// Hydrate the prerendered page in production; render fresh in dev.
if (root.firstElementChild) hydrateRoot(root, <App />);
else createRoot(root).render(<App />);
