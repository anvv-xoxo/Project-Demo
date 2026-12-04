import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { AuthProvider, useAuth } from "./AuthContext";
import LoginPage from "./LoginPage";
import "./styles.css";

function AuthenticatedRoot() {
  const { token, user } = useAuth();
  return token && user ? <App /> : <LoginPage />;
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <AuthProvider>
      <AuthenticatedRoot />
    </AuthProvider>
  </React.StrictMode>,
);
