namespace Acme.Core;

public abstract class BaseWorker
{
    public int Shared;
    protected abstract void Helper();
}
