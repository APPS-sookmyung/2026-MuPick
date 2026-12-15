
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import MusicalCard from '../components/MusicalCard';
import './RecommendResultPage.css';

const API_URL = import.meta.env.VITE_API_URL;

// 중복 작품 제거 후 유사도 높은 순으로 정렬
function getUniqueRecommendations(items) {
  const uniqueItems = new Map();

  items.forEach((item) => {
    const key = String(
      item.work_id ||
      item.name?.trim().toLowerCase() ||
      item.id
    );

    const existing = uniqueItems.get(key);

    if (!existing || item.score > existing.score) {
      uniqueItems.set(key, item);
    }
  });

  return [...uniqueItems.values()]
    .sort((a, b) => b.score - a.score)
    .slice(0, 4);
}

export default function RecommendResultPage({ user, favorites = [] }) {
  const navigate = useNavigate();
  const userName = user?.displayName || '사용자';

  const [recommendations, setRecommendations] = useState([]);
  const [recommendMode, setRecommendMode] = useState('');
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchRecommendations = async () => {
      setLoading(true);
      setError('');

      try {
        let endpoint;
        let body;

        if (favorites.length > 0) {
          endpoint = '/recommend/wishlist';
          body = {
            work_ids: favorites.map(
              (f) => String(f.musicalId || f.id)
            ),
            limit: 4,
            active_only: false,
          };

          setRecommendMode('wishlist');
        } else {
          const savedProfile = sessionStorage.getItem('recommendProfile');

          if (!savedProfile) {
            navigate('/recommend', { replace: true });
            return;
          }

          const parsedProfile = JSON.parse(savedProfile);

          setProfile(parsedProfile);
          setRecommendMode('profile');

          endpoint = '/recommend/profile';
          body = {
            ...parsedProfile,
            limit: 4,
            active_only: false,
          };
        }

        const response = await fetch(`${API_URL}${endpoint}`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(body),
        });

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.detail || '추천 결과를 불러오지 못했습니다.');
        }

        setRecommendations(
          getUniqueRecommendations(data.items || [])
        );
      } catch (err) {
        console.error('추천 결과 조회 실패:', err);
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchRecommendations();
  }, [favorites, navigate]);

  const handleResetProfile = () => {
    sessionStorage.removeItem('recommendProfile');
    navigate('/recommend');
  };

  if (loading) {
    return (
      <div className="recommend-container">
        <h2 className="page-title">맞춤형 추천</h2>
        <p>취향에 맞는 뮤지컬을 찾고 있어요...</p>
      </div>
    );
  }

  return (
    <div className="recommend-container">
      <h2 className="page-title">맞춤형 추천 결과</h2>

      <div className="recommend-card">
        <p className="recommend-title">
          <strong>MuPick's Pick!</strong>
        </p>

        <p className="recommend-reason">
          {recommendMode === 'wishlist'
            ? `${userName}님이 찜한 작품을 분석해 취향에 맞는 공연을 골랐어요!`
            : `${userName}님이 선택한 취향을 바탕으로 공연을 추천해요!`}
        </p>
      </div>

      {error ? (
        <p className="recommend-error">{error}</p>
      ) : recommendations.length > 0 ? (
        <div className="recommend-results">
          {recommendations.map((item) => (
            <div className="recommend-item" key={item.work_id || item.id}>
              <MusicalCard musical={item} />

              <p className="recommend-score">
                유사도 {(item.score * 100).toFixed(1)}%
              </p>

              {item.because?.length > 0 && (
                <p className="recommend-reason">
                  <strong>{item.because[0].name}</strong>과(와) 유사한 작품이에요.
                </p>
              )}

              {item.reasons?.shared_genres?.length > 0 && (
                <p className="recommend-tags">
                  공통 장르: {item.reasons.shared_genres.join(', ')}
                </p>
              )}
            </div>
          ))}
        </div>
      ) : (
        <p className="recommend-empty">
          현재 추천할 만한 작품이 없습니다.
        </p>
      )}

      {recommendMode === 'profile' && (
        <button
          className="taste-submit"
          onClick={handleResetProfile}
        >
          취향 다시 설정하기
        </button>
      )}
    </div>
  );
}
