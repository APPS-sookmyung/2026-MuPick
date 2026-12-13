
import { useState, useEffect } from 'react';
import MusicalCard from '../components/MusicalCard';
import './HomePage.css';

export default function HomePage() {
  const [musicalsData, setMusicalsData] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const itemsPerPage = 12;

  // FastAPI에서 공연 데이터 가져오기
  useEffect(() => {
    const fetchMusicals = async () => {
      try {
        const response = await fetch(`${import.meta.env.VITE_API_URL}/performances`);

        if (!response.ok) {
          throw new Error('공연 데이터를 불러오지 못했습니다.');
        }

        const data = await response.json();
        setMusicalsData(data);
      } catch (err) {
        console.error('공연 데이터 조회 실패:', err);
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchMusicals();
  }, []);

  // 검색 필터링
  const filteredMusicals = musicalsData.filter((m) => {
    const term = searchTerm.toLowerCase().trim();

    return (
      m.name?.toLowerCase().includes(term) ||
      m.genre?.some((g) => g.toLowerCase().includes(term)) ||
      m.volume?.toLowerCase().includes(term)
    );
  });

  // 페이지 계산
  const totalPages = Math.max(
    1,
    Math.ceil(filteredMusicals.length / itemsPerPage)
  );

  const startIndex = (currentPage - 1) * itemsPerPage;
  const currentMusicals = filteredMusicals.slice(
    startIndex,
    startIndex + itemsPerPage
  );

  const handleSearchChange = (e) => {
    setSearchTerm(e.target.value);
    setCurrentPage(1);
  };

  if (loading) {
    return <div className="home-container">공연 데이터를 불러오는 중...</div>;
  }

  if (error) {
    return <div className="home-container">오류: {error}</div>;
  }

  return (
    <div className="home-container">
      <h2 className="page-title">뮤지컬 데이터 조회</h2>

      <div className="search-container">
        <input
          type="text"
          className="search-input"
          placeholder="제목, 장르, 극장 검색"
          value={searchTerm}
          onChange={handleSearchChange}
        />
      </div>

      {currentMusicals.length > 0 ? (
        <div className="musical-grid">
          {currentMusicals.map((m) => (
            <MusicalCard key={m.id} musical={m} />
          ))}
        </div>
      ) : (
        <div className="no-result">검색 결과가 없습니다.</div>
      )}

      <div className="pagination">
        <button
          disabled={currentPage === 1}
          onClick={() => setCurrentPage((prev) => prev - 1)}
        >
          &lt;
        </button>

        {Array.from({ length: totalPages }, (_, index) => (
          <button
            key={index + 1}
            className={currentPage === index + 1 ? 'active' : ''}
            onClick={() => setCurrentPage(index + 1)}
          >
            {index + 1}
          </button>
        ))}

        <button
          disabled={currentPage === totalPages}
          onClick={() => setCurrentPage((prev) => prev + 1)}
        >
          &gt;
        </button>
      </div>
    </div>
  );
}
