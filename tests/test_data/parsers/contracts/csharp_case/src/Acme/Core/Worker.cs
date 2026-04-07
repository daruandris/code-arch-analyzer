using Acme.Support;

namespace Acme.Core;

public class Worker : BaseWorker, IWorker
{
    public int Count;
    public int Size { get; set; }

    public Worker()
    {
        Count = Support.Value;
    }

    public void Run()
    {
        Helper();
        Support.Ping();
        new Support().Touch();
        Count = Support.Value;
        Size = Count;
    }

    protected override void Helper()
    {
        Count = Size;
    }
}
