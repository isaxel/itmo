package controller;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;


@WebServlet(name = "ControllerServlet", urlPatterns = "/controller")
public class ControllerServlet extends HttpServlet {

    private static final String VIEWS = "/WEB-INF/views/";

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp)
            throws ServletException, IOException {
        boolean hasCheckData = req.getParameter("x") != null
                || req.getParameter("y") != null
                || req.getParameter("r") != null;

        if (hasCheckData) {
            req.setAttribute("fromController", Boolean.TRUE);
            req.getServletContext().getNamedDispatcher("AreaCheckServlet").forward(req, resp);
            return;
        }

        HttpSession session = req.getSession(false);
        String page = req.getParameter("page");

        if ("result".equals(page)) {
            if (session != null && session.getAttribute("lastResult") != null) {
                req.getRequestDispatcher(VIEWS + "result.jsp").forward(req, resp);
                return;
            }
        } else if ("error".equals(page)) {
            if (session != null && session.getAttribute("error") != null) {
                req.getRequestDispatcher(VIEWS + "error.jsp").forward(req, resp);
                return;
            }
        } else {
            req.getRequestDispatcher(VIEWS + "index.jsp").forward(req, resp);
            return;
        }
        resp.sendRedirect(req.getContextPath() + "/");
    }
}
