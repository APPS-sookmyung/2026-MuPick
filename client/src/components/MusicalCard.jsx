import { useNavigate } from 'react-router-dom';
import './MusicalCard.css';

export default function MusicalCard({ musical, onBeforeNavigate }) {
  const navigate = useNavigate();

  return (
    <div
      className="musical-card"
      style={{ '--poster': `url("${musical.poster}")` }}
      onClick={() => {
        onBeforeNavigate?.();
        navigate(`/musical/${musical.id}`);
      }}
    >
      <img
        src={musical.poster}
        alt={musical.name}
        className="poster-img"
      />

      <div className="card-info">
        <strong className="musical-title">
          {musical.name}
        </strong>

        <span className="musical-meta">
          {musical.genre?.join(', ')} · {musical.volume}
        </span>
      </div>
    </div>
  );
}
