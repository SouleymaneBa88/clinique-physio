global using Xunit;

using System.Net;
using System.Text;
using Clinique.Core.Services;

namespace Clinique.Tests;

public class ApiClientTests
{
    [Theory]
    [InlineData(HttpStatusCode.OK, true)]
    [InlineData(HttpStatusCode.ServiceUnavailable, false)]
    public async Task Availability_follows_the_http_status(HttpStatusCode status, bool expected)
    {
        var api = CreateClient(_ => new HttpResponseMessage(status));

        Assert.Equal(expected, await api.IsAvailableAsync());
    }

    [Fact]
    public async Task Network_failure_means_unavailable()
    {
        var api = CreateClient(_ => throw new HttpRequestException());

        Assert.False(await api.IsAvailableAsync());
    }

    [Fact]
    public async Task An_expired_access_token_is_renewed_only_once()
    {
        var refreshes = 0;
        var api = CreateClient(request =>
        {
            switch (request.RequestUri!.AbsolutePath)
            {
                case "/api/v1/auth/login":
                    return Tokens("ancien");
                case "/api/v1/auth/refresh":
                    Interlocked.Increment(ref refreshes);
                    return Tokens("nouveau");
                default:
                    return request.Headers.Authorization!.Parameter == "nouveau"
                        ? Json(HttpStatusCode.OK, """{"date":"2026-03-01","appointments":[]}""")
                        : Json(HttpStatusCode.Unauthorized, Error("not_authenticated"));
            }
        });
        await api.LogInAsync("a@example.com", "x");

        var day = new DateOnly(2026, 3, 1);
        await Task.WhenAll(api.GetScheduleAsync(day), api.GetScheduleAsync(day), api.GetScheduleAsync(day));

        Assert.Equal(1, refreshes);
    }

    [Fact]
    public async Task A_refused_renewal_ends_the_session()
    {
        var api = CreateClient(request => request.RequestUri!.AbsolutePath.EndsWith("login")
            ? Tokens("ancien")
            : Json(HttpStatusCode.Unauthorized, Error("not_authenticated")));
        await api.LogInAsync("a@example.com", "x");

        var error = await Assert.ThrowsAsync<ApiException>(() => api.GetAccountAsync());

        Assert.Equal(ApiException.SessionEnded, error.Code);
    }

    [Theory]
    [InlineData("""{"detail":{"code":"invalid_credentials","message":"non"}}""", "invalid_credentials")]
    [InlineData("""{"detail":[{"msg":"champ"}]}""", "invalid_input")]
    [InlineData("""{"detail":"Not Found"}""", "unknown")]
    [InlineData("[]", "unknown")]
    [InlineData("<html>", "unknown")]
    public async Task The_error_code_is_read(string body, string expected)
    {
        var api = CreateClient(_ => Json(HttpStatusCode.BadRequest, body));

        var error = await Assert.ThrowsAsync<ApiException>(() => api.LogInAsync("a@example.com", "x"));

        Assert.Equal(expected, error.Code);
    }

    private static string Error(string code) => $$$"""{"detail":{"code":"{{{code}}}","message":""}}""";

    private static HttpResponseMessage Tokens(string access) => Json(
        HttpStatusCode.OK,
        $$"""{"access_token":"{{access}}","refresh_token":"r","mfa_required":false,"mfa_configured":false}""");

    private static HttpResponseMessage Json(HttpStatusCode status, string body) =>
        new(status) { Content = new StringContent(body, Encoding.UTF8, "application/json") };

    private static ApiClient CreateClient(Func<HttpRequestMessage, HttpResponseMessage> respond) =>
        new(new HttpClient(new StubHandler(respond)) { BaseAddress = new Uri("http://api.test") });

    private sealed class StubHandler(Func<HttpRequestMessage, HttpResponseMessage> respond)
        : HttpMessageHandler
    {
        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request, CancellationToken cancellationToken)
        {
            await Task.Yield();
            return respond(request);
        }
    }
}
