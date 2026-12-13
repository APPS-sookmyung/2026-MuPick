
import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { addFavorite, removeFavorite } from '../services/userService';
import './MusicalPage.css';

export default function MusicalPage({ user, favorites, setFavorites }) {
  const { id } = useParams();
  const navigate = useNavigate();

  const [musical, setMusical] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // FastAPI에서 공연 데이터 가져오기
  useEffect(() => {
    const fetchMusical = async () => {
      try {
        const response = await fetch(`${import.meta.env.VITE_API_URL}/performances`);
        if (!response.ok) {
          throw new Error('공연 데이터를 불러오지 못했습니다.');
        }

        const data = await response.json();

        // 실제 공연 ID는 PF로 시작하는 문자열
        const foundMusical = data.find(
          (m) => String(m.id) === String(id)
        );

        setMusical(foundMusical || null);
      } catch (err) {
        console.error('공연 상세 조회 실패:', err);
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchMusical();
  }, [id]);

  // 찜 여부 확인
  const isLiked = favorites.some(
    (f) => String(f.musicalId || f.id) === String(musical?.id)
  );

  // 찜하기 / 찜 취소
  const toggleFavorite = async () => {
    if (!user) {
      alert('로그인이 필요한 기능입니다.');
      return;
    }

    if (!musical) return;

    if (isLiked) {
      await removeFavorite(user.uid, musical.id);

      setFavorites(
        favorites.filter(
          (f) => String(f.musicalId || f.id) !== String(musical.id)
        )
      );
    } else {
      const selectedTag = '비극적 스토리';

      await addFavorite(user.uid, musical, selectedTag);

      setFavorites([
        ...favorites,
        {
          musicalId: musical.id,
          id: musical.id,
          name: musical.name,
          poster: musical.poster,
          selectedTag: selectedTag
        }
      ]);
    }
  };

  if (loading) {
    return (
      <div className="musical-detail-container">
        공연 정보를 불러오는 중...
      </div>
    );
  }

  if (error) {
    return (
      <div className="musical-detail-container">
        오류: {error}
      </div>
    );
  }

  if (!musical) {
    return (
      <div className="musical-detail-container">
        작품을 찾을 수 없습니다.
      </div>
    );
  }

  return (
    <div className="musical-detail-container">
      {/* 뒤로 가기 */}
      <button
        className="back-btn"
        onClick={() => navigate(-1)}
        aria-label="뒤로가기"
      >
        <svg
          width="24"
          height="24"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M19 12H5" />
          <path d="M12 19l-7-7 7-7" />
        </svg>
      </button>

      {/* 포스터 */}
      <img
        src={musical.poster}
        alt={musical.name}
        className="detail-poster-img"
      />

      {/* 공연 정보 */}
      <div className="detail-info-content">
        <h2 className="detail-title">{musical.name}</h2>

        <p className="detail-meta">
          장르: {musical.genre?.join(', ')}
          {' | '}
          극장: {musical.volume}
        </p>

        <p className="detail-meta">
          공연 기간: {musical.start_date} ~ {musical.end_date}
        </p>

        <p className="detail-meta">
          공연 시간: {musical.time}
          {' | '}
          관람 연령: {musical.age}
        </p>

        <p className="detail-desc">
          {musical.plot}
        </p>

        <p className="detail-meta">
          프로덕션: {musical.production}
        </p>

        {musical.feature?.length > 0 && (
          <p className="tag-info">
            특징: {musical.feature.join(', ')}
          </p>
        )}

        <button className="like-btn" onClick={toggleFavorite}>
          {isLiked ? '❤️ 찜 취소' : '🤍 찜하기'}
        </button>

        {isLiked && (
          <p className="tag-info">
            선택된 이유 태그: #비극적 스토리
          </p>
        )}
      </div>
    </div>
  );
}
