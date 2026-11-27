<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" %>
<%@ taglib prefix="c" uri="jakarta.tags.core" %>
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Результат проверки</title>
    <link rel="stylesheet" href="${pageContext.request.contextPath}/css/style.css">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=EB+Garamond:wght@400;700&display=swap" rel="stylesheet">
</head>
<body>
<header class="header">
    <div class="headerName">Исаева Александра-Ирина Антоновна</div>
    <div class="headerInfo">
        <span class="headerItem">группа: P3309</span>
        <span class="headerItem">вариант: 34116</span>
    </div>
</header>
<main class="main">
    <section class="panel panelNarrow">
        <h2 class="panelTitle">Результат проверки</h2>
        <table class="results">
            <tr><td>Координата X</td><td><c:out value="${sessionScope.lastResult.x}"/></td></tr>
            <tr><td>Координата Y</td><td><c:out value="${sessionScope.lastResult.y}"/></td></tr>
            <tr><td>Радиус R</td><td><c:out value="${sessionScope.lastResult.r}"/></td></tr>
            <tr>
                <td>Результат</td>
                <td class="${sessionScope.lastResult.hit ? 'resultHit' : 'resultMiss'}">
                    ${sessionScope.lastResult.hit ? 'Попадание' : 'Промах'}
                </td>
            </tr>
            <tr><td>Время проверки</td><td>${sessionScope.lastResult.time}</td></tr>
            <tr><td>Время выполнения, мкс</td><td>${sessionScope.lastResult.execMicros}</td></tr>
        </table>
        <p><a class="btn linkBtn" href="${pageContext.request.contextPath}/">Новый запрос</a></p>
    </section>
</main>
</body>
</html>
