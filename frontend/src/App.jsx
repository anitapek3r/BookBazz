import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import Layout from "./components/Layout";
import RequireAuth from "./components/RequireAuth";
import Spinner from "./components/Spinner";
import PublicLayout from "./components/PublicLayout";
import VisitorLayout from "./components/VisitorLayout";
import About from "./pages/About";
import Account from "./pages/Account";
import { ConfirmEmail, ForgotPassword, ResetPassword } from "./pages/AuthLinks";
import Landing from "./pages/Landing";
import { Contact, Privacy, Terms } from "./pages/Legal";
import ListingDetail from "./pages/ListingDetail";
import Market from "./pages/Market";
import NotFound from "./pages/NotFound";
import UserProfile from "./pages/UserProfile";
import ListingForm from "./pages/ListingForm";
import Messages from "./pages/Messages";
import Profile from "./pages/Profile";
import ExploreStats from "./pages/ExploreStats";

export default function App() {
  const { user, checking } = useAuth();
  const { state } = useLocation(); // from: the page that sent a visitor to the login
  if (checking) return <Spinner />;

  return (
    <Routes>
      <Route path="/" element={user ? <Navigate to={state?.from || "/market"} replace /> : <Landing />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="/confirm-email" element={<ConfirmEmail />} />
      <Route element={user ? <Layout /> : <PublicLayout />}>
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/terms" element={<Terms />} />
        <Route path="/contact" element={<Contact />} />
      </Route>
      {/* one layout for all these pages, so Bazz's chat stays open from page to page */}
      <Route element={user ? <Layout /> : <VisitorLayout />}>
        <Route path="/market" element={<Market />} />
        <Route path="/listings/:id" element={<ListingDetail />} />
        <Route path="/about" element={<About />} />
        <Route element={<RequireAuth />}>
          <Route path="/users/:id" element={<UserProfile />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/account" element={<Account />} />
          <Route path="/profile/stats" element={<ExploreStats />} />
          <Route path="/profile/add" element={<ListingForm />} />
          <Route path="/listings/:id/edit" element={<ListingForm />} />
          <Route path="/messages" element={<Messages />} />
          <Route path="/messages/:id" element={<Messages />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  );
}
