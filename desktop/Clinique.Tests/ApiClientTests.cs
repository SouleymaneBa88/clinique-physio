global using Xunit;

using System.Net;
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
