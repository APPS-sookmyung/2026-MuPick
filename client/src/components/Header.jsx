import { Link, useLocation } from 'react-router-dom';
import './Header.css';

export default function Header() {
  const location = useLocation();

  const handleHomeClick = (e) => {
    if (location.pathname === '/home') {
      e.preventDefault();
      sessionStorage.removeItem('home-search-term'); // 검색어 초기화
      window.location.href = '/home'; // 완전 새로고침
    }
  };

  return (
    <header className="app-header">
      <div className="header-inner">
        <Link to="/home" className="header-logo" onClick={handleHomeClick}>
          MuPick
        </Link>

        <nav className="header-nav">
          <Link
            to="/home"
            className={`nav-link ${location.pathname === '/home' ? 'active' : ''}`}
            onClick={handleHomeClick}
          >
            홈
          </Link>
          <Link
            to="/recommend"
            className={`nav-link ${location.pathname === '/recommend' ? 'active' : ''}`}
          >
            추천
          </Link>
          <Link
            to="/mypage"
            className={`nav-link ${location.pathname === '/mypage' ? 'active' : ''}`}
          >
            마이페이지
          </Link>
        </nav>
      </div>
    </header>
  );
}
