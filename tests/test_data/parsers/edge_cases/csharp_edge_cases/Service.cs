using System;
using MyCompany.Models;

namespace MyCompany.Services
{
    public abstract class BaseProcessor {
        public abstract void Process();

        protected void Log() {
        }
    }

    public partial class DataProcessor : BaseProcessor, IEntity {
        public int Id { get; set; }
        private Point _location;
        public event Action? Changed;

        public DataProcessor() {
        }

        public override void Process() {
            int HelperLocal(int x) {
                return x + 1;
            }

            this.Process(1);
            this.Id = 42;
            Log();
            HelperLocal(Id);
        }

        public void Process(int level) {
            _location.X = 10;
            Changed?.Invoke();
        }
    }
}
