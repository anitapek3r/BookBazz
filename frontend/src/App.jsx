import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import Layout from "./components/Layout";
import RequireAuth from "./components/RequireAuth";
import Spinner from "./components/Spinner";
import About from "./pages/About";
import Landing from "./pages/Landing";
import ListingDetail from "./pages/ListingDetail";
import Market from "./pages/Market";
import NotFound from "./pages/NotFound";
import UserProfile from "./pages/UserProfile";
import ListingForm from "./pages/ListingForm";
import Messages from "./pages/Messages";
import { ForgotPassword, ResetPassword } from "./pages/Passwords";
import Profile from "./pages/Profile";
import ExploreStats from "./pages/ExploreStats";
import Settings from "./pages/Settings";
import ShelfReader from "./pages/ShelfReader";

export default function App() {
  const { user, checking } = useAuth();
  if (checking) return <Spinner />;

  return (
    <Routes>
      <Route path="/" element={user ? <Navigate to="/market" replace /> : <Landing />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route path="/market" element={<Market />} />
        <Route path="/listings/:id" element={<ListingDetail />} />
        <Route path="/users/:id" element={<UserProfile />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/profile/stats" element={<ExploreStats />} />
        <Route path="/profile/settings" element={<Settings />} />
        <Route path="/profile/add" element={<ListingForm />} />
        <Route path="/profile/shelf" element={<ShelfReader />} />
        <Route path="/listings/:id/edit" element={<ListingForm />} />
        <Route path="/messages" element={<Messages />} />
        <Route path="/messages/:id" element={<Messages />} />
        <Route path="/about" element={<About />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
